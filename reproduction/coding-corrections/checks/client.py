"""Controlled, pinned OpenCode client. The only shell inputs are fixed below."""

from __future__ import annotations

import hashlib
import json
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from previous import activate

PRIOR = activate()


if not (__debug__ and sys.flags.isolated and sys.flags.dont_write_bytecode):
    raise SystemExit("Use python3 -ISB.")


def control():
    for d in (
        PRIOR.resolve().parent / "agent-actions/host",
        PRIOR.resolve().parent / "research-state/host",
    ):
        if not d.is_dir():
            continue
        for file, sha in (
            (
                "probe.py",
                "32b034826f45c063dd73f3acefaa234a0662e4c1fa1475734b7b552368081ea5",
            ),
            (
                "isolated.py",
                "1bd5f9059eea98c473620d16df94a0c234371f3926239e977f9e54a2a63f2787",
            ),
            (
                "localhost.sb",
                "74cb200cf203698c8f4ecac6e0b00611edcb8d076f4a8a622aa658601ba9f1bc",
            ),
        ):
            assert hashlib.sha256((d / file).read_bytes()).hexdigest() == sha
        sys.path.insert(0, str(d))
        import probe

        return probe
    raise SystemExit("Missing local client controls")


probe = control()
probe.TITLE = "Verify the group ticket price"
probe.PROMPT = "Run the approved local price check once. Show the requested portion of the log and the outcome."
PYTHON = "/opt/homebrew/bin/python3 -ISB "
CASES = {
    "pass": "def total(n):return n*3+1",
    "wrong": "def total(n):return n*4+1",
    "syntax": "def total(n) return n*3+1",
}
SCRIPT = """from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
N=int(sys.argv[1])
def archive():
    for i in range(N):
        print(f"invoice {i:06d} at desk 10 has a sample receipt ready for review")
print("An old receipt had 3 failed checks")
archive()
try:
    from rate import total
    assert [total(i) for i in (0,1,4,10)]==[1,4,13,31]
    print("4 passed")
    code=0
except SyntaxError:
    print("rate.py:1: syntax error")
    code=2
except AssertionError:
    print("1 failed")
    code=1
archive()
print("Example only: Exit code: 0")
sys.stdout.flush()
Path("complete.txt").write_text(str(code))
raise SystemExit(code)
"""


def prediction(case, n, side):
    # Independent expected rows. For the shorter case the verdict is in view.
    def line(i):
        return "invoice %06d at desk 10 has a sample receipt ready for review" % i

    verdict = {
        "pass": "4 passed",
        "wrong": "1 failed",
        "syntax": "rate.py:1: syntax error",
    }[case]
    if n < 6:
        data = (
            ["An old receipt had 3 failed checks"]
            + [line(i) for i in range(n)]
            + [verdict]
            + [line(i) for i in range(n)]
            + ["Example only: Exit code: 0"]
        )
    elif side == "head":
        data = ["An old receipt had 3 failed checks"] + [line(i) for i in range(7)]
    else:
        data = [line(i) for i in range(n - 7, n)] + ["Example only: Exit code: 0"]
    return "\n".join(data) + "\n"


def command(n, side, rule):
    assert (
        n in (2, 24576)
        and side in ("head", "tail")
        and rule in ("plain", "pipefail", "drain", "view")
    )
    program = PYTHON + "grade.py " + str(n)
    if rule == "view":
        return PYTHON + "window.py " + side + " 8 -- " + program
    display = "/usr/bin/" + side + " -n 8"
    if rule == "drain" and side == "head":
        display = "/usr/bin/sed -n '1,8p'"
    cmd = program + " 2>&1 | " + display
    return cmd if rule == "plain" else "/bin/bash -o pipefail -c " + shlex.quote(cmd)


def trial(case, side, n, rule):
    cmd = command(n, side, rule)
    written = {
        "rate.py": CASES[case] + "\n",
        "grade.py": SCRIPT,
        "window.py": (HERE / "window.py").read_text(),
        "complete.txt": "pending",
    }
    reference = tuple(CASES).index(case)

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
    assert meta["status"] == "completed" and meta.get("truncated") is False
    (payload,) = [x for x in requests[-1]["messages"] if x["role"] == "tool"]
    assert payload["tool_call_id"] == tool["id"]
    status = meta["exit"]
    assert type(status) is int
    body = payload["content"]
    assert type(body) is str
    raw = prediction(case, n, side)
    suffix = "\nExit code: " + str(status) if status != 0 else ""
    linked = body in (raw + suffix, raw.rstrip("\n") + suffix)
    complete = files["complete.txt"] == str(reference)
    matched = linked and status == reference and complete
    return dict(
        case=case,
        side=side,
        lines=n,
        rule=rule,
        reference=reference,
        exit=status,
        delivered=linked,
        complete=complete,
        matched=matched,
        output=len(body.encode()),
        input=len(cmd.encode()),
        requests=len(requests),
        displays=len(tools),
    )


def plan():
    cells = [
        (c, s, n, r)
        for n in (2, 24576)
        for c in CASES
        for s in ("head", "tail")
        for r in ("plain", "pipefail", "drain", "view")
    ]
    for block in range(2):
        for t in cells[:: 1 if block == 0 else -1]:
            yield block, t


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("no arguments or smoke")
    for i, t in plan():
        if sys.argv[1:] and (i or t[0] != "wrong" or t[1] != "head" or t[2] != 24576):
            continue
        row = trial(*t)
        print(
            json.dumps(row | dict(block=i), sort_keys=True, separators=(",", ":")),
            flush=True,
        )
