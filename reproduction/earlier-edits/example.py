"""A fabricated session for the portable engineering reducer. No client needed."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "core"))
from observe import pool


def sample():
    yield dict(kind="user")
    for i, (kind, duration, run, finish, inputs, meta) in enumerate(
        [
            ("grep", 150, 50, 90, {}, {}),
            ("read", 220, 100, 120, {}, {}),
            (
                "patch",
                510,
                460,
                480,
                {},
                dict(
                    files=[
                        dict(file=key, status="modified")
                        for key in ("main.py", "test_main.py")
                    ]
                ),
            ),
            (
                "shell",
                900,
                130,
                870,
                dict(command="python3 -m pytest -q"),
                dict(exit=0),
            ),
        ]
    ):
        start = 1000 + 2000 * i
        message = dict(
            time=dict(
                created=start,
                firstToken=start + 10,
                streamed=start + run + 10,
                completed=start + duration,
            ),
            tokens=dict(input=100 + i, output=20 + i, reasoning=12),
            snapshot=dict(start="a" if i < 3 else "b", end="a" if i < 2 else "b"),
        )
        part = dict(
            type="tool",
            name=kind,
            time=dict(created=start + 20, ran=start + run, completed=start + finish),
            state=dict(status="completed", input=inputs, metadata=meta),
        )
        yield dict(kind="assistant", linked=True, message=message, parts=[part])


def exercise():
    v = pool([("demo", sample())])
    f = v["field"]
    r = f["native"]
    q = v["input_clocks"]["stable"]
    assert f["scope"]["n"] == 4 and r["n"] == 1 and r["ms"] == 220
    assert r["post"] == 130 and r["concurrent"] == 350 and r["advance"] == 350
    assert q["ready"] == 180 and q["early"] == 620 and q["gain"] == 440
    print("One retained lookup. One later lookup takes", r["ms"], "ms.")
    print("Keeping both lookups could hide", r["concurrent"], "ms of verification.")
    print(
        "Removing the second lookup and also checking after the edit saves at most",
        r["advance"],
        "ms.",
    )
    print("Adding the two gains directly would count", r["double_count"], "ms twice.")
    print(
        "Separately, starting during the patch arguments adds up to",
        q["gain"],
        "ms over waiting for the arguments.",
    )


if __name__ == "__main__":
    if sys.argv[1:] == ["--jsonl"]:
        for event in sample():
            print(json.dumps(event, separators=(",", ":")))
    elif len(sys.argv) == 1:
        exercise()
    else:
        sys.exit("Pass --jsonl to emit the four-decision input.")
