"""Verify aggregate identities, the paper's tables and figure, and optional raw replay."""

import argparse
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECOND = 1_000_000


def read(name):
    return json.loads((HERE / name).read_bytes())


def digests(name):
    for line in (HERE / name).read_text().splitlines():
        expected, file = line.split(maxsplit=1)
        assert hashlib.sha256((HERE / file).read_bytes()).hexdigest() == expected, file


def assert_numeric(out):
    if isinstance(out, dict):
        for value in out.values():
            assert_numeric(value)
    elif isinstance(out, list):
        for value in out:
            assert_numeric(value)
    else:
        assert out is None or (type(out) in (int, float) and math.isfinite(out))


def eq(x, y):
    assert math.isclose(x, y, rel_tol=1e-11, abs_tol=1e-10), (x, y)


def checks(d):
    assert_numeric(d)
    for sample in ("own", "common"):
        for c in d[sample].values():
            for k in ("n", "us"):
                eq(
                    c["detected"][k],
                    sum(
                        c[f][k]
                        for f in (
                            "background",
                            "interrupted",
                            "timed_out",
                            "error",
                            "timeout_short",
                            "conditional",
                            "multiple",
                            "unclear",
                            "side_agent",
                            "clock_invalid",
                            "no_adjacent",
                            "short",
                            "compatible",
                        )
                    ),
                )
                eq(c["eligible"][k], c["compatible"][k] + c["short"][k])
                assert (
                    c["date_intersects"][k]
                    <= c["date_read"][k]
                    <= c["date_query"][k]
                    <= c["eligible"][k]
                )
                assert c["within60"][k] <= c["compatible"][k]
            assert c["compatible"]["us"] <= c["compatible_gap_us"] <= c["execution_us"]
    for summary in (
        d["primary"],
        *d["sensitivity"].values(),
        *d["shared_ranks"].values(),
        *d["concentration"]["H"]["delete"],
    ):
        eq(summary["G"], summary["T_SO"] - summary["T_OS"])
        eq(summary["H"], summary["W_SO"] - summary["W_OS"])
        eq(summary["G"], summary["R"] + summary["H"])
        eq(summary["G"], summary["T_S_charged"] - summary["T_O_charged"])
        eq(summary["H"], summary["W_S_charged"] - summary["W_O_charged"])
        eq(summary["envelope"][0], summary["R"] - summary["W_O_charged"])
        eq(summary["envelope"][1], summary["R"] + summary["W_S_charged"])
        for stats in summary["signs"].values():
            assert sum(stats.values()) == summary["tasks"]


def tables(d, stress):
    out = {}

    def row(*cells):
        return " & ".join(cells) + r" \\"

    body = []
    for field, label in (
        ("background", "Backgrounded"),
        ("error", "Error reported"),
        ("multiple", "Multiple calls on step"),
        ("side_agent", "Possible side agent"),
        ("no_adjacent", "No eligible adjacent step"),
        ("compatible", "Compatible"),
        ("detected", "All detected"),
    ):
        if field == "detected":
            body.append(r"\midrule")
        fields = [label]
        for code in ("S", "O"):
            item = d["common"][code][field]
            fields.extend((str(item["n"]), f"{item['us'] / SECOND:,.1f}"))
        body.append(row(*fields))
    out["inventory"] = "\n".join(body)
    b = d["sensitivity"]
    r = d["shared_ranks"]
    delete = d["concentration"]["H"]["delete"]
    body = []
    for label, stats in (
        ("Primary", d["primary"]),
        ("Empty error stream", b["empty_stderr"]),
        ("Within one minute", b["within60"]),
        ("No background flag in trial", b["no_background"]),
        ("Shared ranks, all pairs", r["product"]),
        ("Same rank only", r["paired"]),
        ("Omit largest contribution", delete[0]),
        ("Omit two largest", delete[1]),
    ):
        if label == "Shared ranks, all pairs":
            body.append(r"\midrule")
        body.append(
            row(
                label,
                str(stats["pairs"]),
                *(f"{stats[k]:,.2f}" for k in ("G", "H", "R")),
            )
        )
    out["sensitivity"] = "\n".join(body)
    out["stress"] = "\n".join(
        row(
            label,
            *(
                f"{stress[field][k]['mean']:,.2f}"
                for k in ("product", "marginal", "assignment")
            ),
        )
        for label, field in (
            ("None", "none"),
            ("Compatible timers", "compatible"),
            ("All detected timers", "detected"),
        )
    )
    points = []
    for rank, label, k in ((3, "Gap", "G"), (2, "Timers", "H"), (1, "Residual", "R")):
        values = [
            d["primary"][k],
            *d["bootstrap"][k]["range"],
            *d["leave_one_out"][k]["range"],
        ]
        points.append(f"{rank}/{label} ${k}$/" + "/".join(f"{x:.2f}" for x in values))
    out["intervals"] = ",\n".join(points)
    return out


def verify(paper, root):
    digests("implementation.sha256")
    digests("SHA256SUMS")
    d = read("test.json")
    stress = read("stress.json")
    checks(read("dev.json"))
    checks(d)
    assert_numeric(stress)
    eq(stress["none"]["product"]["mean"], d["primary"]["G"])
    eq(stress["compatible"]["product"]["mean"], d["primary"]["envelope"][0])
    for k in ("none", "compatible", "detected"):
        assert (
            stress[k]["marginal"]["mean"]
            <= stress[k]["assignment"]["mean"]
            <= stress[k]["product"]["mean"]
        )
    if paper:
        source = paper.read_text()
        for k, rows in tables(d, stress).items():
            assert source.count(f"% BEGIN {k}\n{rows}\n% END {k}") == 1, k
    if root:
        from analyze import analyze
        from stress import stress as replay
        from timers import cohort

        digests("inputs.sha256")
        order = read("../research-frontier/results-test.json")["consistent"]["policies"]
        for k in ("SO", "OS"):
            eq(d["primary"]["T_" + k], order[k]["execution"])
        for split in ("dev", "test"):
            trials = cohort(root, split)
            assert analyze(trials) == read(split + ".json")
            if split == "test":
                assert replay(trials) == stress


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", type=Path)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Use Python with assertions enabled")
    verify(args.paper, args.root)
    print("All requested checks passed.")
