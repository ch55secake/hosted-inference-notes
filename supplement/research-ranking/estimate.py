"""Recompute paired hit, model resource, and timing comparisons."""

import json
import random
import sys
from collections import Counter

from verify_ranks import packet
from views import MODES, ROOT

DRAWS = 10000
SEED = 261228


def outcome(row, arm):
    name, _, action = arm.partition("/")
    if name == "bm25":
        chosen = row["lexical"]
        prompt, output, tenths_us = 0, 0, 0
    else:
        facts = row["arms"][name]
        chosen = facts["predictions"][action or "chosen"]
        prompt, output = facts["input"], facts["output"]
        tenths_us = round(facts["ms"] * 10000)
    hits = [n in row["gold"] for n in chosen]
    return (
        int(any(hits)),
        prompt + 4 * output,
        tenths_us,
        int(any(hits[:1])),
        prompt,
        output,
    )


def report(data, arm):
    results = [outcome(d, arm) for d in data]
    hits, units, time, ones, x, y = map(sum, zip(*results))
    return {
        "n": len(data),
        "hit1": ones,
        "hit5": hits,
        "input": x,
        "output": y,
        "units": units,
        "seconds": time / 1e7,
        "units_per_hit": units / hits if hits and units else None,
    }


def stats(aggregate):
    n, a, b, u, v, t, s = aggregate
    return (
        100 * (a - b) / n,
        100 * (1 - u * b / (v * a)) if a and b and v and u else None,
        100 * (1 - t / s) if t and s else None,
    )


def compare(data, arm, baseline):
    a = [outcome(d, arm) for d in data]
    b = [outcome(d, baseline) for d in data]
    pairs = list(zip(a, b, strict=True))
    values = [(1, x[0], y[0], x[1], y[1], x[2], y[2]) for x, y in pairs]
    out = {
        "wins": sum(x[0] > y[0] for x, y in pairs),
        "losses": sum(x[0] < y[0] for x, y in pairs),
        "both": sum(x[0] and y[0] for x, y in pairs),
        "faster": sum(x[2] < y[2] for x, y in pairs) if baseline != "bm25" else None,
    }
    rnd = random.Random(SEED)
    boot = [
        stats(list(map(sum, zip(*rnd.choices(values, k=len(values))))))
        for _ in range(DRAWS)
    ]
    base = stats(list(map(sum, zip(*values))))
    for k, value, group in zip(
        ("hit_change_pp", "units_per_hit_saved_pct", "elapsed_saved_pct"),
        base,
        zip(*boot),
        strict=True,
    ):
        if baseline == "bm25" and k != "hit_change_pp":
            continue
        usable = sorted(w for w in group if w is not None)
        out[k] = {
            "value": value,
            "undefined": len(group) - len(usable),
            "ci95": [usable[249], usable[9749]] if len(usable) == DRAWS else None,
        }
    return out


def audit(data):
    report_data = {
        "n": len(data),
        "target_rows": sum(len(d["gold"]) for d in data),
        "retained_rows": sum(d["retained"] for d in data),
        "short_possible": sum(bool(d["retained"]) for d in data),
        "bm25": report(data, "bm25"),
        "arms": {},
    }
    for m in MODES:
        out = report_data["arms"][m] = report(data, m)
        flags = Counter()
        for r in data:
            flags.update(r["arms"][m]["flags"])
        out["flags"] = dict(flags)
        more = data[0]["arms"][m]["predictions"]
        out["other"] = {
            k: report(data, m + "/" + k)["hit5"] for k in more if k != "chosen"
        }
    breakdown = Counter()
    for d in data:
        full = outcome(d, "full-list")[0]
        short = outcome(d, "short-scores")[0]
        state = (
            "both"
            if full and short
            else "full_only"
            if full
            else "short_only"
            if short
            else "neither"
        )
        flag = "available" if d["retained"] else "absent"
        breakdown[flag + "/" + state] += 1
        assert not short or flag == "available"
    report_data["retention"] = dict(breakdown)
    return report_data


def estimates(data):
    out = {"all": audit(data)}
    for name in ("earlier", "extra"):
        out[name] = audit([d for d in data if d["part"] == name])
    out["paired"] = {
        a + " vs " + b: compare(data, a, b)
        for a, b in (
            ("short-scores", "full-list"),
            ("short-scores", "bm25"),
            ("short-scores", "short-list"),
            ("full-scores", "full-list"),
            ("short-list", "full-list"),
            ("short-scores", "full-scores"),
            ("short-scores", "full-list/filled"),
            ("short-scores", "short-list/filled"),
            ("short-scores/top20_fill", "bm25"),
        )
    }
    return out


if __name__ == "__main__":
    if sys.argv[1:] not in (["4"], ["7"]):
        raise SystemExit("Pass 7 or 4 to select the model.")
    records, _ = packet(ROOT / f"ranked-{sys.argv[1]}.jsonl")
    print(json.dumps(estimates(records), indent=2, sort_keys=True))
