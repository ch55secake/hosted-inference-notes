"""Offline checks of recorded experiments for the collection and its supplements.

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
from hashlib import file_digest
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
    if expected and expected.endswith(".jsonl"):
        if (root / expected).read_text() != proc.stdout:
            raise ValueError(f"Ledger mismatch in {expected}")
    elif expected:
        compare(
            json.loads((root / expected).read_text()), json.loads(proc.stdout), expected
        )
    skips = " (optional dependency checks omitted)" if "skipped=" in proc.stderr else ""
    print("  ", where, *args, "OK" + skips, flush=True)


def fingerprints(where, manifest):
    folder = HERE / ("research-" + where)
    for entry in (folder / manifest).read_text().splitlines():
        value, filename = entry.split()
        source = (folder / filename).resolve()
        if not source.is_relative_to(HERE):
            raise ValueError(filename)
        with source.open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != value:
                raise ValueError(
                    f"File changed since {manifest} was written: {filename}"
                )
    print("  ", where, manifest, "OK", flush=True)


def earlier():
    run("", "verify_earlier.py")


def thirteen():
    run("rescue", "verify.py")


def fourteen():
    run("toolrounds", "test_lineview.py")
    run("toolrounds", "audit.py")
    run("address", "test_codec.py")
    run("address", "test_translate.py")
    run("address", "test_neighbors.py")
    run("address", "neighbors.py", expected="neighbors.json")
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


def sixteen():
    fingerprints("handles", "recovery.sha256")
    run("handles", "../run_identity.py", "handles")
    run("handles/archive", "test_labels.py")
    run("handles/archive", "audit.py")
    run("handles", "-m", "unittest", "test_handles", "test_recover")
    run("handles", "recount.py", expected="recount.json")
    for size in ("7", "4"):
        run("handles", "analyze.py", size, expected=f"results-{size}.json")
        run("handles", "recover.py", size, expected=f"fallback-{size}.json")


def eighteen():
    fingerprints("colab", "phases.sha256")
    run("colab", "-m", "unittest", "test_route_phase", "test_phases")
    run("colab", "precommit.py")
    fingerprints("gate", "frozen.sha256")
    run("gate", "recount.py", expected="recount.json")
    run("gate", "checks.py", expected="checks.json")
    run("gate", "-m", "unittest", "test_router", "test_online", "test_flow")
    for size in ("7", "4"):
        run("gate", "estimate.py", size, expected=f"results-{size}.json")


def twenty_two():
    fingerprints("inverse", "protocol.sha256")
    fingerprints("inverse", "transfer.sha256")
    fingerprints("inverse", "release.sha256")
    run("inverse", "-m", "unittest", "test_inverse", "test_transfer")
    run("inverse", "verify.py")


def twenty_three():
    fingerprints("reread", "protocol.sha256")
    run("reread", "-m", "unittest", "discover")


def twenty_four():
    fingerprints("guard", "frozen.sha256")
    fingerprints("guard", "implementation.sha256")
    fingerprints("guard", "seal.sha256")
    fingerprints("guard", "audit.sha256")
    run("guard", "-m", "unittest", "discover")
    run("guard", "explore.py", expected="exploratory.json")
    run("guard", "develop.py", expected="development.json")
    run("guard", "estimate.py", expected="results.json")
    run("guard", "estimate.py", "--switches", expected="switches.jsonl")
    run("guard", "recount.py")


def twenty_five():
    fingerprints("duplex", "fixed.sha256")
    fingerprints("duplex", "paged.sha256")
    fingerprints("duplex", "middle.sha256")
    run("duplex", "-m", "unittest", "test_duplex")
    run("duplex", "middle.py", expected="middle.json")
    run("duplex-transfer", "-m", "unittest", "discover")
    run("duplex-transfer", "reproduce.py")
    for split in ("dev", "test"):
        run("duplex", "score.py", split, expected=f"{split}.json")


def twenty_six():
    fingerprints("spans", "release.sha256")
    run("spans", "-m", "unittest", "test_features", "test_compact")
    run("spans", "verify.py")


STUDIES = {
    "01-12": earlier,
    "13": thirteen,
    "14": fourteen,
    "15": fifteen,
    "16": sixteen,
    "18": eighteen,
    "22": twenty_two,
    "23": twenty_three,
    "24": twenty_four,
    "25": twenty_five,
    "26": twenty_six,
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
