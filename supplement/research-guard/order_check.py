"""Exploratory deletion order replay on study 15 alone. No new measurements."""

import itertools
import json

from records import HERE, rows, verify
from rule import consistent


def compare():
    verify(HERE / "frozen.sha256")
    old = rows(HERE.parent / "research-splice" / "test-fast.jsonl")
    visible = {t["id"]: t["drop"] for t in rows(HERE / "dev-visible.jsonl")}
    observations = []
    for row in old:
        s = row["meta"]["source"]
        if row["id"] in visible and s["n"] > 2:
            observations.append(
                [(d["wall_us"], consistent(s, d, "guard")) for d in visible[row["id"]]]
            )

    def cost(order):
        charge = jobs = 0
        for trials in observations:
            for i in order:
                us, ok = trials[i]
                charge += us
                jobs += 1
                if not ok:
                    break
        return {"elapsed_us": charge, "workers": jobs, "order": [i + 1 for i in order]}

    options = [cost(p) for p in itertools.permutations(range(4))]
    return {
        "starts": len(observations),
        "all_workers": 4 * len(observations),
        "all_us": sum(us for group in observations for us, _ in group),
        "displayed_prefix": options[0],
        "cheapest_prefix": min(options, key=lambda q: q["elapsed_us"]),
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
