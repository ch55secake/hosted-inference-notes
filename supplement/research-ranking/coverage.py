"""Post-plan lexical controls and oracle bounds using only the frozen positions."""

import json
from math import comb
from statistics import median

from verify_ranks import inputs


def summarize(data, catalog):
    targets = [set(catalog[r["key"]][1]["visible"]) for r in data]

    def counts(rows):
        prof = [
            (len(set(ns) & t), len(ns)) for ns, t in zip(rows, targets, strict=True)
        ]
        return {
            "displayed": sum(n for _, n in prof),
            "median": median(n for _, n in prof),
            "min": min(n for _, n in prof),
            "max": max(n for _, n in prof),
            "targets": sum(g for g, _ in prof),
            "cases": sum(bool(g) for g, _ in prof),
            "random_five": sum(1 - comb(n - g, 5) / comb(n, 5) for g, n in prof),
        }

    return {
        "cases": len(data),
        "bm25_at_1": sum(r["best"][0] in t for r, t in zip(data, targets, strict=True)),
        "bm25_at_5": counts(r["best"][:5] for r in data)["cases"],
        "first_five": counts(r["full"][:5] for r in data)["cases"],
        "full": counts(r["full"] for r in data),
        "centers": counts(r["best"] for r in data),
        "short": counts(r["short"] for r in data),
        "prompt_tokens": {
            m: sum(r["arms"][m]["input"] for r in data) for m in sorted(data[0]["arms"])
        },
    }


if __name__ == "__main__":
    _, examples, meta = inputs()
    out = {"all": summarize(examples, meta)}
    for subset in ("earlier", "extra"):
        out[subset] = summarize([t for t in examples if t["cohort"] == subset], meta)
    print(json.dumps(out, indent=2, sort_keys=True))
