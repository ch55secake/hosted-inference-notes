"""Relate the engineering checks to the pre-existing feedback replies."""

import json

from history import rows, selected
from probe import signature
from repeat import HERE, accepts

GAPS = (0, 0.125, 0.25, 0.5, 1, 2)


def tally(part, records):
    cohort = []
    for line, ref in zip(records, selected(part), strict=True):
        assert line["id"] == ref["id"] and line["part"] == part
        assert line["snapshot"] == signature("7")
        old, new = (ref["calls"][f] for f in ("rewrite", "retry"))
        assert line["prompt_sha"] == new["prompt_sha"] and line["input"] == new["input"]
        assert line["before_sha"] == old["answer_sha"]
        v = line["verification"]
        if v:
            assert 0 <= v["prefix"] <= v["draft"] <= 512
            assert v["match"] == (v["prefix"] == v["draft"])
            assert v["gap"] >= 0
        cohort.append((v, old["answer_sha"] == new["answer_sha"], new["output"]))
    result = {}
    for h in GAPS:
        joint = [(match, n) for v, match, n in cohort if accepts(v, h)]
        result[str(h)] = {
            "accepted": len(joint),
            "different": sum(not m for m, _ in joint),
            "old_output": sum(n for _, n in joint),
        }
    return {
        "requests": len(cohort),
        "eligible": sum(v is not None for v, _, _ in cohort),
        "identical": sum(m for _, m, _ in cohort),
        "total_output": sum(n for _, _, n in cohort),
        "margins": result,
    }


if __name__ == "__main__":
    data = rows(HERE / "probe.jsonl")
    assert len(data) == 201
    print(
        json.dumps(
            {k: tally(k, [r for r in data if r["part"] == k]) for k in ("test", "he")},
            indent=2,
            sort_keys=True,
        )
    )
