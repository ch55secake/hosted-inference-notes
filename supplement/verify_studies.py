"""One offline entry point for the recorded experiments in papers 01 through 15.

Python 3.11+ standard library only. No model calls or task program execution.
Run this file from the supplement. Supply one or more two-digit numbers
to check individual papers starting at 13. Use '01-12' for the early group. Verification never regenerates a result file.
"""

import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def compare(a, b, name):
    if isinstance(a, dict):
        if not isinstance(b, dict) or a.keys() != b.keys():
            raise ValueError(f"Different fields in {name}")
        for k in a:
            compare(a[k], b[k], f"{name}/{k}")
    elif isinstance(a, list):
        if not isinstance(b, list) or len(a) != len(b):
            raise ValueError(f"Different lengths in {name}")
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            compare(x, y, f"{name}/{i}")
    elif isinstance(a, float):
        if type(b) not in (float, int) or not math.isclose(
            a, b, rel_tol=1e-11, abs_tol=1e-9
        ):
            raise ValueError(f"Different estimates in {name}")
    elif type(a) is not type(b) or a != b:
        raise ValueError(f"Different values in {name}")


def run(where, *args, expected=None):
    root = HERE / ("research-" + where) if where else HERE
    # Only the scripts named here are executed. No source from an observation
    # or a generated answer is passed to an interpreter.
    proc = subprocess.run(
        [sys.executable, "-E", "-s", "-S", "-B", *args],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
        env={"PATH": os.defpath, "HF_HUB_OFFLINE": "1"},
    )
    if proc.returncode:
        raise SystemExit(
            f"{where} {' '.join(args)} failed\n{proc.stdout}\n{proc.stderr}"
        )
    if expected:
        compare(
            json.loads((root / expected).read_text()), json.loads(proc.stdout), expected
        )
    skips = " (optional dependency checks omitted)" if "skipped=" in proc.stderr else ""
    print("  ", where, *args, "OK" + skips, flush=True)


def earlier():
    run("", "verify_earlier.py")


def thirteen():
    run("rescue", "verify.py")


def fourteen():
    run("toolrounds", "test_lineview.py")
    run("toolrounds", "audit.py")
    run("address", "test_codec.py")
    run("address", "test_translate.py")
    run("address", "score.py", "--sdk-only")
    for suffix in ("", "2"):
        log = "live" + suffix + ".jsonl"
        for tool, out in (
            ("score", "results"),
            ("tolerant", "sensitivity"),
            ("timing", "timing"),
        ):
            run("address", tool + ".py", log, expected=out + suffix + ".json")


def fifteen():
    run(
        "splice",
        "-m",
        "unittest",
        "test_edits.TestFormat",
        "test_policies",
        "test_controller",
        "test_recovery",
        "test_burden",
    )
    run("splice", "verify.py")
    run("splice", "test_controller.py", "test.jsonl", "he.jsonl")


STUDIES = {
    "01-12": earlier,
    "13": thirteen,
    "14": fourteen,
    "15": fifteen,
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("papers", nargs="*")
    papers = parser.parse_args().papers or list(STUDIES)
    if sys.version_info < (3, 11) or not __debug__:
        parser.error("Use Python 3.11+ with assertions enabled")
    if unknown := set(papers) - set(STUDIES):
        parser.error("Unknown papers " + ", ".join(sorted(unknown)))
    for paper in papers:
        print("Paper", paper, flush=True)
        STUDIES[paper]()
    print("Offline study checks passed")
