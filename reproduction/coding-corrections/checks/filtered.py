"""Separate the status of a fixed text search from the status of the test suite."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from framework import PYTHON, SUITE, probe

PATTERNS = {"all": "Checking", "diagnostic": "FAIL", "absent": "NO_SUCH_MARK"}
METHODS = ("plain", "pipefail", "drain", "separate")


def command(query, method):
    assert method in METHODS and query in PATTERNS
    program = PYTHON + "suite.py 4096"
    pattern = PATTERNS[query]
    if method == "separate":
        return "/bin/bash checked-lines.bash 8 " + pattern + " -- " + program
    base = program + " 2>&1 | LC_ALL=C /usr/bin/grep -aF -e " + pattern + " | "
    unit = (
        "LC_ALL=C /usr/bin/sed -n '1,8p'" if method == "drain" else "/usr/bin/head -n 8"
    )
    return (
        base + unit
        if method == "plain"
        else "/bin/bash -o pipefail -c " + shlex.quote(base + unit)
    )


def trial(case, query, method):
    assert case in ("pass", "wrong")
    ref = int(case == "wrong")
    cmd = command(query, method)
    written = {
        "suite.py": SUITE,
        "rate.py": "def total(n):return n*3+1" + ("+int(n==16)" if ref else "") + "\n",
        "complete.txt": "pending",
        "checked-lines.bash": (HERE / "checked-lines.bash").read_text(),
    }

    def configure(cfg, work, profile):
        assert cfg["providers"]["lab"]["settings"]["baseURL"].startswith(
            "http://127.0.0.1:"
        )
        cfg["agents"]["build"]["permissions"].append(
            dict(action="shell", resource="*", effect="allow")
        )

    requests, tools, files = probe.run(
        [[("shell", dict(command=cmd))]],
        extension=False,
        custom=configure,
        files=written,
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
    assert meta["status"] == "completed" and not meta["truncated"]
    (payload,) = [x for x in requests[-1]["messages"] if x["role"] == "tool"]
    assert payload["tool_call_id"] == tool["id"]
    status = meta["exit"]
    body = payload["content"]
    assert type(status) is int and type(body) is str
    suffix = "Exit code: " + str(status) if status != 0 else ""
    assert body.endswith(suffix)
    view = body.removesuffix(suffix).strip()

    def desc(i):
        return (
            "Checking the total charge for package %06d with the default ticket price"
            % i
        )

    expected = ""
    if query == "all":
        expected = "\n".join(desc(i) + " ... ok" for i in range(8))
    if query == "diagnostic" and ref:
        expected = desc(16) + " ... FAIL\nFAIL: " + desc(16) + "\nFAILED (failures=1)"
    if expected:
        visible = view == expected
    else:
        visible = body == (
            "(no output, exit code 0)" if not status else "(no output)\n" + suffix
        )
    complete = files["complete.txt"] == f"4096,{ref}"
    return dict(
        case=case,
        rule=method,
        query=query,
        reference=ref,
        exit=status,
        complete=complete,
        visible=visible,
        empty=not expected,
        output=len(body.encode()),
        input=len(cmd.encode()),
        correct=complete and status == ref,
        matched=complete and status == ref and visible,
    )


def plan():
    cells = [
        (case, query, method)
        for case in ("pass", "wrong")
        for query in PATTERNS
        for method in METHODS
    ]
    for i in range(2):
        for t in cells[:: 1 if not i else -1]:
            yield i, t


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("no arguments or smoke")
    for i, t in plan():
        if sys.argv[1:] and (i or t[2] != "separate" or t[1] == "all"):
            continue
        print(
            json.dumps(
                trial(*t) | dict(block=i), sort_keys=True, separators=(",", ":")
            ),
            flush=True,
        )
