"""Reconstruct the frozen benchmark and write only aggregated statistics."""

import argparse
import json
from pathlib import Path

from opus import OPUS
from policy import evaluate
from records import MODELS, collect
from source import MODEL, TASKS, development


def summarize(sizes, data, preliminary=False):
    out = {}
    for section in ("development", "evaluation"):
        for model, levels in MODELS.items():
            for task in TASKS:
                if (section, model, task, "low") not in data:
                    continue
                rows = {e: data[section, model, task, e] for e in levels}
                cases = set.intersection(*(set(v) for v in rows.values()))
                for cohort in ("strict", "labeled") if model == OPUS else ("full",):
                    panel = {
                        k: {e: rows[e][k] for e in levels}
                        for k in cases
                        if cohort != "strict" or all(rows[e][k].strict for e in levels)
                    }
                    name = "/".join((section, model, task, cohort))
                    out[name] = evaluate(
                        panel,
                        sizes,
                        levels,
                        uncertainty=section == "evaluation" and not preliminary,
                        capacity_check=model == MODEL,
                    )
                    out[name]["incomplete_projects"] = sum(
                        development(k) == (section == "development") for k in sizes
                    ) - len(cases)
                    print(name, len(panel), "projects", flush=True)
    return out


def dump(path, obj):
    path.write_text(
        json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--evaluation", action="store_true", help="include the locked evaluation panel"
    )
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    sizes, data, audit = collect(args.root, which=(True, False) if args.evaluation else (True,))
    result = summarize(sizes, data)
    dump(args.output / "audit.json", audit)
    dump(args.output / "results.json", result)
