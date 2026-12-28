"""Independent stock unittest exercise. Fixed synthetic prices, no external provider."""

from __future__ import annotations

import json
import re
import shlex
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from client import PYTHON, probe

SUITE = """from pathlib import Path
import sys, unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rate import total

size = int(sys.argv[1])
class Price(unittest.TestCase):
    def __init__(self, n):
        super().__init__("runTest")
        self.n = n
    def __str__(self):
        return "Checking the total charge for package %06d with the default ticket price" % self.n
    def runTest(self):
        self.assertEqual(total(self.n), 1 + 3 * self.n)

cases = unittest.TestSuite(Price(i) for i in range(size))
result = unittest.TextTestRunner(verbosity=2).run(cases)
status = int(not result.wasSuccessful())
Path("complete.txt").write_text("%d,%d" % (result.testsRun,status))
raise SystemExit(status)
"""
PAIRS = [("all", "direct")] + [
    (side, method)
    for side in ("head", "tail")
    for method in ("plain", "pipefail", "drain", "view")
]


def command(n, side, method):
    assert (side, method) in PAIRS and n in (32, 4096)
    program = PYTHON + "suite.py " + str(n)
    if method == "direct":
        return program
    if method == "view":
        return PYTHON + "window.py " + side + " 8 -- " + program
    unit = "/usr/bin/" + side + " -n 8"
    if method == "drain" and side == "head":
        unit = "/usr/bin/sed -n '1,8p'"
    expr = program + " 2>&1 | " + unit
    return (
        expr if method == "plain" else "/bin/bash -o pipefail -c " + shlex.quote(expr)
    )


def trial(case, n, side, method):
    assert case in ("pass", "wrong")
    ref = int(case == "wrong")
    cmd = command(n, side, method)
    written = {
        "suite.py": SUITE,
        "rate.py": "def total(n):return n*3+1" + ("+int(n==16)" if ref else "") + "\n",
        "complete.txt": "pending",
        "window.py": (HERE / "window.py").read_text(),
    }

    def configure(cfg, work, profile):
        assert cfg["providers"]["lab"]["settings"]["baseURL"].startswith(
            "http://127.0.0.1:"
        )
        cfg["agents"]["build"]["permissions"].append(
            dict(action="shell", resource="*", effect="allow")
        )

    timestamps = []

    def call(doc):
        timestamps.append(time.monotonic_ns())
        return [("shell", dict(command=cmd))]

    def reply(doc):
        timestamps.append(time.monotonic_ns())
        return "Checked the workshop invoice."

    requests, tools, files = probe.run(
        [call, reply], extension=False, custom=configure, files=written
    )
    assert len(requests) == 2 and len(tools) == 1
    assert all(files[p] == q for p, q in written.items() if p != "complete.txt")
    tool = tools[0]
    state = tool["state"]
    assert (
        tool["tool"] == "shell"
        and state["status"] == "completed"
        and state["input"]["command"] == cmd
    )
    meta = state["metadata"]["metadata"]
    assert meta["status"] == "completed"
    (payload,) = [x for x in requests[-1]["messages"] if x["role"] == "tool"]
    assert payload["tool_call_id"] == tool["id"]
    status = meta["exit"]
    body = payload["content"]
    assert type(status) is int and type(body) is str
    suffix = "\nExit code: " + str(status) if status != 0 else ""
    assert body.endswith(suffix)
    view = body.removesuffix(suffix).rstrip("\n")
    prefix = "\n".join(
        "Checking the total charge for package %06d with the default ticket price ... ok"
        % i
        for i in range(8)
    )
    summary = "FAILED (failures=1)" if ref else "OK"
    head = view.startswith(prefix)
    tail = bool(
        re.search(
            r"Ran " + str(n) + r" tests in [0-9.]+s\n\n" + re.escape(summary) + r"$",
            view,
        )
    )
    visible = (
        view == prefix
        if side == "head"
        else tail and len(view.split("\n")) == 8
        if side == "tail"
        else True
    )
    complete = files["complete.txt"] == f"{n},{ref}"
    a, b = timestamps
    assert b > a
    elapsed = round((b - a) / 1000)
    wire = len(probe.pack(requests[-1])) - len(probe.pack(requests[0]))
    return dict(
        case=case,
        n=n,
        side=side,
        rule=method,
        reference=ref,
        exit=status,
        complete=complete,
        visible=visible,
        head=head,
        tail=tail,
        truncated=meta.get("truncated") is True,
        output=len(body.encode()),
        input=len(cmd.encode()),
        correct=complete and status == ref,
        matched=complete and status == ref and visible,
        us=elapsed,
        delta_bytes=wire,
    )


def plan():
    cells = [
        (case, n, side, method)
        for case in ("pass", "wrong")
        for n in (32, 4096)
        for side, method in PAIRS
    ]
    for i in range(2):
        for t in cells[:: 1 if not i else -1]:
            yield i, t


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("no arguments or smoke")
    for i, t in plan():
        if sys.argv[1:] and (
            i or t[0] != "wrong" or t[1] != 4096 or t[3] not in ("direct", "view")
        ):
            continue
        print(
            json.dumps(
                trial(*t) | dict(block=i), sort_keys=True, separators=(",", ":")
            ),
            flush=True,
        )
