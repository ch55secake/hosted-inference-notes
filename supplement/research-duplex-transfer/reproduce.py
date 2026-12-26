"""Validate both ledgers and optionally rebuild directly from the two pinned archives."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import fold_report
import report

HERE = report.HERE


def verify():
    for filename in ("protocol.sha256", "exploration.sha256"):
        for line in (HERE / filename).read_text().splitlines():
            digest, name = line.split("  ")
            assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
    base = report.load(HERE / "ledger.jsonl")
    assert report.report(base) == json.loads((HERE / "summary.json").read_bytes())
    new = fold_report.load(HERE / "folds.jsonl", base)
    assert fold_report.summarize(new) == json.loads((HERE / "folds.json").read_bytes())
    print("The plan, follow-up note, shared libraries, ledgers and summaries verify.")


def rebuild(data):
    env = {
        **os.environ,
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "RAYON_NUM_THREADS": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    command = [
        "uv",
        "run",
        "--offline",
        "--no-project",
        "--python",
        "3.13",
        str(HERE / "extract.py"),
        str(data.resolve()),
    ]
    with tempfile.TemporaryDirectory() as output:
        copy = Path(output) / "checked.jsonl"
        with subprocess.Popen(command, stdout=subprocess.PIPE, env=env) as process:
            assert process.stdout is not None
            try:
                replay = subprocess.run(
                    [
                        sys.executable,
                        "-E",
                        "-s",
                        "-S",
                        "-B",
                        str(HERE / "fold.py"),
                        str(copy),
                    ],
                    check=False,
                    stdin=process.stdout,
                    env=env,
                )
            finally:
                process.stdout.close()
            assert process.wait() == replay.returncode == 0
        assert copy.read_bytes() == (HERE / "folds.jsonl").read_bytes()
    print("Every episode agrees with the fixed and exploratory ledgers.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, nargs="?")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    verify()
    if args.data:
        rebuild(args.data)
