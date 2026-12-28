"""Mac-only live client reproduction. Requires the two pinned local binaries."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from checker import binary, compile_one
from fixture import CONFIG, DEFAULTS, fixture, identity
from plan import MODES, one, plan, summary
from wire import trial


def main():
    assert len(sys.argv) == 1
    target = binary(os.environ["HIN_COMPILER"])
    expected = {}
    for lib, case, gap, mode, b, rank in plan():
        final = fixture(case)[3]
        if lib == "default":
            final[CONFIG] = DEFAULTS
        if case != "rejected" and identity(final) not in expected:
            expected[identity(final)] = compile_one(target, final)
    # Equal numbers of warm-up sessions per schedule.
    for mode in MODES:
        one(trial(target, "minimal", "direct", 0, mode))
    rows = []
    for i, p in enumerate(plan(), 1):
        data = trial(target, *p)
        one(data)
        if data["used"]:
            control = expected[data["used"]]
            assert all(
                control[k] == data[j]
                for k, j in [
                    ("ok", "verdict"),
                    ("version", "used"),
                    ("diagnostic", "diagnostic"),
                ]
            )
        rows.append(data)
        print(json.dumps(data, sort_keys=True, separators=(",", ":")), flush=True)
        if i % 30 == 0:
            print("Checked", i, "client sessions", file=sys.stderr, flush=True)
    print("Completed", summary(rows)["scope"], file=sys.stderr)


if __name__ == "__main__":
    main()
