"""Recompute a timed comparison from one complete client/experiment.py capture."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import summary


def main():
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -ISB client/summarize.py run.jsonl")
    rows = [json.loads(s) for s in Path(sys.argv[1]).read_bytes().splitlines()]
    print(json.dumps(summary(rows), indent=1, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
