"""Fresh-shell timing on fixed synthetic literals. No archive access or input."""

import json
import os
import platform
import random
import shutil
import statistics
import subprocess
import tempfile
from pathlib import Path
from time import perf_counter_ns

from literal import lower

HERE = Path(__file__).resolve().parent
SIZES = (128, 1024, 8192, 32768, 65536)
PAIRS = 40
SEED = 261240
ENV = {"PATH": "/bin:/usr/bin", "LC_ALL": "C"}


def synthetic(size):
    sentence = (
        "alpha's ordinary text, backslash \\ and percent signs % for the fixture.\n"
    )
    return (sentence * (size // len(sentence) + 1))[: size - 1] + "\n"


def fixture(size):
    text = synthetic(size)
    return "cat > result <<'PAYLOAD'\n" + text + "PAYLOAD\n:\n", text.encode()


def measure(size, changed, bash, where):
    command, expected = fixture(size)
    target = where / "result"
    target.write_bytes(b"")
    start = perf_counter_ns()
    if changed:
        command = lower(command).rewrite()
    result = subprocess.run(
        [bash, "--noprofile", "--norc", "-c", command],
        env=ENV,
        cwd=where,
        capture_output=True,
        timeout=10,
        check=True,
    )
    elapsed = perf_counter_ns() - start
    assert len(expected) == size and target.read_bytes() == expected
    assert result.stdout == result.stderr == b""
    return elapsed


def summarize(records):
    assert len(records) == len(SIZES) * PAIRS
    summary = {}
    for n in SIZES:
        group = [v for v in records if v["body_bytes"] == n]
        assert (
            len(group) == PAIRS and sum(v["builtin_first"] for v in group) == PAIRS // 2
        )
        delta = sorted(v["cat_ns"] - v["builtin_ns"] for v in group)
        summary[str(n)] = {
            "median_cat_ns": statistics.median(v["cat_ns"] for v in group),
            "median_builtin_ns": statistics.median(v["builtin_ns"] for v in group),
            "median_reduction_ns": statistics.median(delta),
            "pairs_faster": sum(k > 0 for k in delta),
            "p10_ns": delta[PAIRS // 10 - 1],
            "p90_ns": delta[9 * PAIRS // 10 - 1],
        }
    return summary


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    bash = shutil.which("bash")
    if not bash:
        raise RuntimeError("Bash 5 is required")
    check = subprocess.run(
        [
            bash,
            "--noprofile",
            "--norc",
            "-c",
            'echo "$BASH_VERSION"; type -t cat; type -t printf',
        ],
        env=ENV,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert check[0].startswith("5.") and check[1:] == ["file", "builtin"]
    order = [
        (n, choice)
        for n in SIZES
        for choice in (False, True)
        for _ in range(PAIRS // 2)
    ]
    random.Random(SEED).shuffle(order)
    rows = []
    base = HERE.parent / ".frontier/parallel"
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as root:
        where = Path(root)
        for n, first in order:
            result = {"body_bytes": n, "builtin_first": first}
            for changed in (first, not first):
                result["builtin_ns" if changed else "cat_ns"] = measure(
                    n, changed, bash, where
                )
            rows.append(result)
    report = {
        "system": platform.system(),
        "release": os.uname().release,
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "bash": check[0],
        "seed": SEED,
        "summary": summarize(rows),
        "pairs": rows,
    }
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
