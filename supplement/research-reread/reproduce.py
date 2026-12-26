# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "numpy==2.5.5"]
# ///
"""Regenerate the main results in memory and optionally reparse both parquet files."""

import argparse
import json
from pathlib import Path

from archive import ledger
from crosscheck import check
from report import result

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "data",
        type=Path,
        nargs="?",
        help="directory containing dev.parquet and test.parquet",
    )
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled")
    raw_check = json.loads((HERE / "crosscheck.json").read_text())
    for split in ("dev", "test"):
        path = HERE / (split + ".jsonl")
        if args.data is not None:
            with path.open() as f:
                for x, y in zip(ledger(args.data, split), f, strict=True):
                    assert json.dumps(x, separators=(",", ":")) + "\n" == y
            assert check(args.data, path) == raw_check[split]
            print(split, "both source parsers agree", flush=True)
        assert result(path) == json.loads(path.with_suffix(".json").read_text())
        print(split, "all bounds and repository intervals agree", flush=True)
