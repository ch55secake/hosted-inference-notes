"""Produce the numerical rows and plot coordinates in the accompanying manuscript."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def row(*cells):
    return " & ".join(cells) + r" \\"


def source():
    d = read("test")
    cases = [d[k]["cases"] for k in ("S", "O")]
    inventory = []
    for label, key in (
        ("All tool calls", "tools"),
        ("All Read calls", "reads"),
        ("Only Read call in step", "singleton"),
        ("Multiple reads with other tools", "mixed"),
        ("Session excluded", "guard"),
        ("Unsupported arguments or type", "unsupported"),
        ("Eligible Read calls", "candidate"),
        ("Eligible steps", "candidate_steps"),
        ("Trials with eligible steps", "trials_with_candidate"),
    ):
        inventory.append(row(label, *(f"{c[key]:,}" for c in cases)))
    cost = []
    for label, p in (
        ("Separate requests", "single"),
        ("Exact arguments", "exact"),
        ("Whole files", "whole"),
        ("Whole files and same-path ranges", "path"),
        ("Range vector", "vector"),
        ("Range vector with shared loads", "shared"),
    ):
        vals = []
        for k in ("S", "O"):
            v = d[k]["width"]["8"][p]
            vals.extend(f"{v[key]:,}" for key in ("dispatches", "load_saved"))
        cost.append(row(label, *vals))
    quantities = []
    for label, key in (
        ("Separate requests", "beyond_single"),
        ("Whole files", "beyond_whole"),
        ("Whole files and ranges by path", "beyond_path"),
    ):
        parts = []
        for k in ("S", "O"):
            v = d[k]["paired"][key]
            a, b = v["interval_pct"]
            parts.append(f"{v['per_100_Read']:.2f} [{a:.2f}, {b:.2f}]")
        quantities.append(row(label, *parts))
    stress = read("overfetch")
    bounds = []
    for label, key in (
        ("Recorded source rows requested", "requested_unique_rows"),
        ("Rows in all distinct files", "all_whole_rows"),
        ("Requests with fixed path grouping", "planned_path"),
        ("Requests after repacking by path", "repacked_path"),
        ("Requests with range vectors", "planned_vector"),
        ("Steps requiring extra source rows", "steps_needing_extra"),
        ("Minimum additional source rows", "minimum_extra"),
    ):
        bounds.append(row(label, *(f"{stress[k][key]:,}" for k in ("S", "O"))))
    host = read("host")
    medians = []
    for label, key in (
        ("In process", "direct"),
        ("In process, shared loads", "resident"),
        ("One at a time", "serial"),
        ("Four connections", "parallel"),
        ("Pipelined", "pipeline"),
        ("Whole files", "whole"),
        ("Whole files and ranges by path", "path"),
        ("Range vector", "vector"),
        ("Vector with shared loads", "shared"),
        ("Vector with parallel loads", "fanout"),
    ):
        if key in ("serial", "whole"):
            medians.append(r"\midrule")
        medians.append(
            row(
                label,
                *(
                    f"{host[c]['methods'][key]['all_ns'] / 1e6:.3f}"
                    for c in (
                        "small",
                        "slices",
                        "mixed",
                        "large",
                        "last_slow",
                        "all_slow",
                    )
                ),
            )
        )
    lines = []
    for case in ("last_slow", "all_slow"):
        for key in ("parallel", "shared", "fanout"):
            m = host[case]["methods"][key]
            lines.append(
                f"{6 - len(lines)}/{m['first_ns'] / 1e6:.3f}/{m['all_ns'] / 1e6:.3f}"
            )
    return {
        "inventory": "\n".join(inventory),
        "cost": "\n".join(cost),
        "quantities": "\n".join(quantities),
        "bounds": "\n".join(bounds),
        "medians": "\n".join(medians),
        "lines": ",\n".join(lines),
    }


if __name__ == "__main__":
    for k, body in source().items():
        print(f"% BEGIN {k}\n{body}\n% END {k}")
