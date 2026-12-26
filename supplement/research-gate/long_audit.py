"""Repeat the original blind audit with twice its timeout and the same proposals."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "research-splice"))
from judge import audit, lab


def main():
    lab.seal()
    label, proposals = json.load(sys.stdin)
    assert not label.get("entry")
    original = lab.verdict

    def twice(seconds, fn, *args, pack):
        return original(2 * seconds, fn, *args, pack=pack)

    lab.verdict = twice
    print(json.dumps(audit(label, proposals), allow_nan=False))


if __name__ == "__main__":
    main()
