"""Generate numeric LaTeX table bodies or compare them with the standalone paper."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def line(*values):
    return " & ".join(map(str, values)) + r" \\"


def policies(data):
    models = data["models"]
    for name in (
        "always",
        "unique",
        "two",
        "stable",
        "guard",
        "probe",
        "nonempty",
        "first",
        "all",
    ):
        if name in ("two", "probe"):
            yield r"\midrule"
        a, b = (models[k]["policies"][name] for k in ("7", "4"))
        assert a["calls"] == b["calls"]
        head = [name.capitalize(), a["calls"]]
        if name in ("always", "unique"):
            head.extend(["--", "--"])
        else:
            v = models["7"]["switches"][name + "-vs-unique"]
            head.extend([v["added"], v["wrong"]])
        for size, x in zip(("7", "4"), (a, b), strict=True):
            head.extend([x["solved"], x["false"]])
            if name in ("always", "unique"):
                head.extend(["--", "--"])
            else:
                t = models[size]["switches"][name + "-vs-unique"]
                head.extend([t["gains"], t["losses"]])
        yield line(*head)


def bracket(v):
    if v["value"] is None:
        return "--"
    if v["ci95"] is None:
        return rf"${v['value']:.2f}$"
    a, b = v["ci95"]
    return rf"${v['value']:.2f}\;[{a:.2f},{b:.2f}]$"


def intervals(data):
    models = data["models"]
    for comparator in ("unique", "two", "always"):
        if comparator != "unique":
            yield r"\midrule"
        yield (
            r"\multicolumn{3}{l}{\emph{Guard versus "
            + comparator.capitalize()
            + r"}} \\"
        )
        measures = [
            ("Calls per solve", "calls_per_solve_saved_pct"),
            ("Solves", "solve_pp"),
            ("False acceptances", "false_pp"),
        ]
        if comparator == "unique":
            measures += [
                ("Weighted tokens per solve", "weighted_per_solve_saved_pct"),
                ("Serial time per solve", "serial_per_solve_saved_pct"),
            ]
        for title, k in measures:
            yield line(
                title,
                *(
                    bracket(models[size]["paired"]["guard-vs-" + comparator][k])
                    for size in ("7", "4")
                ),
            )


def costs(data):
    models = data["models"]
    for size in ("7", "4"):
        if size == "4":
            yield r"\midrule"
        for name in ("always", "unique", "two", "guard", "probe", "all"):
            a = models[size]["policies"][name]
            yield line(
                size + "B",
                name.capitalize(),
                f"{a['prompt']:,}",
                f"{a['output']:,}",
                *(
                    f"{a[k + '_us'] / 1e6:.1f}"
                    for k in ("generation", "model_check", "local", "serial")
                ),
            )


def local(data):
    costs = data["common"]["work"]
    for k in (
        "unique",
        "two",
        "guard",
        "prefix",
        "stable",
        "probe",
        "nonempty",
        "first",
        "all",
    ):
        v = costs[k]
        yield line(
            k.capitalize(),
            v.get("deletion_workers", 0),
            v.get("probe_workers", 0),
            v.get("confirm_workers", 0),
            *(
                f"{v.get(t + '_us', 0) / 1e6:.2f}"
                for t in ("deletion", "probe", "confirm", "local")
            ),
        )


def error_rate(report):
    if not report["exact95"]:
        return "--"
    low, high = (100 * x for x in report["exact95"])
    return rf"${100 * report['fraction']:.1f}\;[{low:.1f},{high:.1f}]$"


def errors(data):
    models = data["models"]
    for label, group in (
        ("Pairs", "two-vs-unique"),
        ("Larger stable sets", "guard-vs-two"),
        ("Combined", "guard-vs-unique"),
        ("All ambiguities", "all-vs-unique"),
    ):
        a, b = (models[s]["switches"][group] for s in ("7", "4"))
        assert a["error"] == b["error"]
        yield line(
            label,
            a["added"],
            error_rate(a["error"]),
            error_rate(a["loss"]),
            error_rate(b["loss"]),
        )


def bodies(data):
    for builder in (policies, intervals, errors, local, costs):
        tag = builder.__name__
        yield "\n".join(["% BEGIN " + tag, *builder(data), "% END " + tag])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", type=Path)
    path = p.parse_args().check
    d = json.loads((HERE / "results.json").read_text())
    if path is None:
        print("\n".join(bodies(d)))
    else:
        text = path.read_text()
        for table in bodies(d):
            if text.count(table) != 1:
                raise ValueError("Table mismatch: " + table.splitlines()[0])
        print("All five numeric tables match the public estimates.")
