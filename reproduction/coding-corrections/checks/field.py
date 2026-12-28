"""Apply the visible status screen to foreground shells only."""

import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "flow")]
from reader import get_tools, input_groups, name, text, valid
from signs import hidden_case


def collect(events):
    c = Counter()
    for v in events:
        if v["kind"] != "assistant":
            continue
        c["calls"] += 1
        for p in get_tools(v["parts"]):
            if name(p) != "shell":
                continue
            c["shells"] += 1
            state = p.get("state") or {}
            inp = state.get("input") or {}
            meta = state.get("metadata") or {}
            if (
                not valid(p)
                or type(meta.get("exit")) is not int
                or inp.get("background") not in (False, None)
            ):
                continue
            c.update(hidden_case(inp.get("command"), text(p), meta["exit"] == 0))
    return c


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Supply GROUP=FILE arguments")
    c = Counter()
    try:
        for _, events in input_groups(sys.argv[1:]):
            c.update(collect(events))
    except Exception:
        raise SystemExit("Invalid local events.") from None
    print(json.dumps(c, sort_keys=True, indent=1))
