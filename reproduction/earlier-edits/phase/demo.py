"""Local demonstration with invented event streams. No I/O other than stdout."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frames import CASES, WITH_TOOL, stimulus
from observer import Hint


def trace(k, clean):
    h = Hint()
    events = []
    for i, stage in enumerate(stimulus(k, 1)):
        for event in stage:
            action = h.feed(event)
            if action:
                events.append(action + " at stage " + str(i))
    last = h.close(clean)
    if last:
        events.append(last + " by host")
    return ", ".join(events) if events else "no preview"


if __name__ == "__main__":
    for name in CASES:
        print(f"{name:>12}  {trace(name, name not in WITH_TOOL)}")
    print("  host error  " + trace("early", False))
