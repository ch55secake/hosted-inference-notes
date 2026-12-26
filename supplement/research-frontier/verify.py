"""Recompute all paper 30 local estimates and optionally reproject raw caches."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def equal(actual, expected, key="root"):
    if type(expected) is float:
        assert type(actual) in (float, int) and math.isfinite(actual)
        assert math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-10), key
    elif isinstance(expected, dict):
        assert type(actual) is dict and actual.keys() == expected.keys(), key
        for k in actual:
            equal(actual[k], expected[k], key + "." + k)
    elif isinstance(expected, list):
        assert type(actual) is list and len(actual) == len(expected), key
        for j, (a, b) in enumerate(zip(actual, expected, strict=True)):
            equal(a, b, f"{key}[{j}]")
    else:
        assert type(expected) is type(actual) and actual == expected, key


def run(*args, folder=HERE):
    return subprocess.check_output(
        [sys.executable, "-E", "-s", "-S", "-B", *args], cwd=folder
    )


def check(name, *args):
    expected = json.loads((HERE / name).read_bytes())
    equal(json.loads(run(*args)), expected, name)


def verify(a):
    for label in (
        "frozen.sha256",
        "identity.sha256",
        "implementation.sha256",
        "SHA256SUMS",
    ):
        for line in (HERE / label).read_text().splitlines():
            digest, name = line.split("  ")
            assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, (
                name
            )
    run("-m", "unittest", "-q", "test_policy", "test_recount", "test_order_audit")
    check("names.json", "identity.py")
    check("turns.json", "turns.py")
    check("example.json", "order_audit.py", "csv", "example.csv", "basic", "large")
    for name in ("dev", "test", "all"):
        check(f"results-{name}.json", "estimate.py", name)
        check(f"recount-{name}.json", "recount.py", name)
        if a.raw and name != "all":
            for script, option in (("identity", "--split"), ("turns", "--part")):
                body = run(script + ".py", "--raw", a.raw, option, name)
                assert body == (HERE / f"{script}-{name}.jsonl").read_bytes()
    ceiling = json.loads((HERE / "ceilings.json").read_bytes())
    cli = ["order_audit.py", "paper"]
    if a.transfer:
        chosen = a.transfer / "selected.jsonl"
        timing = a.transfer / "timing-selected.jsonl"
        check("transfer-bounds.json", "transfer_bounds.py", chosen)
        cli.extend(["--transfer", chosen, "--timing", timing])
    else:
        del ceiling["zero2repo"], ceiling["zero2repo_timing"]
    equal(json.loads(run(*cli)), ceiling)
    if a.paper:
        print(run("paper.py", "--paper", a.paper).decode().strip())
    else:
        run("paper.py")
    print(
        "Recomputed all 765 trial comparisons, price and gate scenarios, call counts and terminal pairing bounds."
    )
    print(
        "External check",
        "replayed both local projections."
        if a.transfer
        else "verified aggregate arithmetic only.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("raw", "transfer", "paper"):
        parser.add_argument("--" + key, type=lambda s: Path(s).resolve())
    if not __debug__:
        parser.error("Use assertions")
    verify(parser.parse_args())
