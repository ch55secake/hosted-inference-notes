"""Check article tables, timings, event summaries and optionally the two raw archives."""

import argparse
import json
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

import bench
import estimate
import measure
import recount
import timeline
import workloads

HERE = Path(__file__).resolve().parent


def record(key):
    return json.loads((HERE / (key + ".json")).read_bytes())


def check_paper(source):
    doc = source.read_text()

    def row(label, vals):
        text = label + " & " + " & ".join(map(str, vals)) + r"\\"
        assert doc.count(text) == 1, text

    test = record("test-summary")
    letters = [
        record("dev-summary")["sole"],
        test["sole"],
        test["relaxed"],
        test["speaking"],
    ]
    for title, key in [
        ("Eligible launch", "eligible"),
        ("Next action matches", "aligned"),
        ("Same output limit", "compatible"),
        ("Still running", "active"),
        ("Exited", "exit"),
        ("Exited, identical explicit yield", "same_yield"),
        ("Exited, displayed wait zero", "zero"),
    ]:
        row(title, [v[key] for v in letters])
    for label, letter in zip(
        ("Sole session", "Relaxed", "Progress"), letters[1:], strict=True
    ):
        row(
            label,
            [letter["horizons"][str(t)] for t in measure.TIMES] + [letter["exit"]],
        )
    for label, key in (
        ("Finish at 5", "fast"),
        ("Silent to 185", "quiet"),
        ("Silent to 460", "long_job"),
        ("Progress at 10, end 185", "early"),
        ("Progress at 115, end 185", "middle"),
        ("Exit 3 at 185", "failed"),
        ("All schedules", "all"),
    ):
        run = record("host")[key]
        row(
            label,
            [run[m]["receipts"] for m in bench.POLICIES]
            + [f"{run[m]['median_data_ms']:.1f}" for m in bench.POLICIES],
        )
    assert "Working paper 31" in doc and doc.strip().endswith(r"\end{document}")


def verify(a):
    for name in (
        "frozen.sha256",
        "implementation.sha256",
        "host.sha256",
        "workloads.sha256",
        "SHA256SUMS",
    ):
        for line in (HERE / name).read_text().splitlines():
            pin, path = line.split("  ")
            assert sha256((HERE / path).read_bytes()).hexdigest() == pin, path
    assert bench.summary(record("timings")["rows"]) == record("host")
    assert workloads.summary(record("local")["rows"]) == record("workloads")
    assert timeline.check() == record("timeline")
    extra = record("recount")
    for panel in measure.PANELS:
        native = panel.startswith("native-")
        summary = record(panel + "-summary")
        counts = Counter(summary["counts"])
        broad = Counter(extra[panel]["counts"])
        assert (
            broad["turns"] == counts["calls"]
            and broad["relaxed"] == summary["relaxed"]["exit"]
        )
        assert counts["sessions"] == (3 if native else 5) * summary["tasks"]
        assert counts["calls"] >= broad["pure"] >= broad["all_exit"]
        assert counts["writes"] >= counts["empty"] >= broad["poll_actions"]
        assert broad["matches"] == counts["sole_exit"]
        assert broad["progress_match"] == counts["speaking_exit"]
        root = a.native if native else a.terminal
        if native:
            assert (
                counts["calls"] - counts["usage_records"]
                == broad["unaccounted_windows"]
            )
            assert bool(counts["irregular"]) != summary["valid_calls"]
            assert not broad["unaccounted_with_tools"]
            assert ("per_call" in summary["relaxed"]) == summary["valid_calls"]
        else:
            data = record(panel)
            assert estimate.analyze(panel, data) == summary
        if root:
            raw = measure.projection(root, panel)
            if not native:
                assert raw == record(panel)
            assert estimate.analyze(panel, raw) == summary
            assert recount.audit(root, panel) == extra[panel]
    subprocess.run(
        [
            sys.executable,
            "-E",
            "-s",
            "-S",
            "-B",
            "-m",
            "unittest",
            "-q",
            "test_measure",
            "test_wait",
        ],
        cwd=HERE,
        check=True,
    )
    if a.paper:
        check_paper(a.paper)
    print("Verified both timing experiments, 40,880 schedules and archive counts.")
    print("Raw archive checks", bool(a.terminal), bool(a.native))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("terminal", "native", "paper"):
        p.add_argument("--" + key, type=Path)
    if not __debug__:
        p.error("Enable assertions")
    verify(p.parse_args())
