"""Independent replay of the matched study using only the standard library.

Run python3 independent.py for JSON from the adjacent measurements.jsonl.
Add --fetch to compare every measurement with both pinned sources first.
The download path parses data only. No upstream programs are executed.

output(rows) maps panel:reference:alternative to the full comparison.
All two-arm arrays follow this order. Changes are fractions, except for
rate_difference (requests per pass) and pass_fraction (difference of
fractions). Undefined quantities are null. Prices are in 10^-18 dollars.
Intervals use finite draws, with excluded counts under undefined.
Round and task indices match the projection. Paired grade cells use 1
for a complete pass and 0 otherwise, reference digit first.
"""

import argparse
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from random import Random

import design


PAIRS = {
    "screen-style": [("slimskills", "style"), ("style", "stylebare"),
                     ("slimskills", "stylebare")],
    "final-django": [("stock", "concise")],
    "screen-django": [("stock", "concise"), ("stock", "stock2"),
                      ("stock2", "concise")],
    "screen-tools": [("slim", "slimconcise")],
    "language": [("turkish", "turkishIn"), ("stock", "chinese"),
                 ("stock", "turkish"), ("stock", "turkishIn")],
    "final-small": [("stock", "concise")],
    "default-small": [("stock", "slimskills")],
}
PRIMARY = "screen-style:slimskills:style"
COUNTS = ("passed", "of", "input", "output", "cacheRead", "cacheWrite",
          "tokens", "turns", "compactions", "tools")
CHARACTERS = ("finalChars", "interimChars")
METRICS = ("rate", "requests", "turns", "price", "output", "pass_fraction")
DRAWS = 20_000
SEED = 2026122644
MULTIPLIER = 10**18
KEY_HASH = "e6ee205738f6a9430870d0b8ee8cfc088c8c2d5ce9346cd1f1505c33d32c263b"


def key(row):
    return row["panel"], row["task"], row["round"], row["arm"]


def from_source(records):
    projected = []
    for (panel, task, n, arm), data in records.items():
        calls, costs = data["calls"], data["costs"]
        if isinstance(calls, str):
            calls, costs = json.loads(calls), json.loads(costs)
        price = Decimal(str(data["cost"])) * MULTIPLIER
        if costs != [data["cost"]] or price != int(price):
            raise ValueError("cost components or precision")
        projected.append(dict(
            panel=panel, task=design.PANELS[panel][0].index(task), round=n,
            arm=arm, price=int(price), seconds=str(data["seconds"]), calls=calls,
            **{name: data[name] for name in COUNTS},
            **{name: data.get(name) for name in CHARACTERS},
        ))
    return sorted(projected, key=key)


def validate(rows):
    expected = sorted((p, design.PANELS[p][0].index(t), n, a)
                      for p, t, n, a in design.keys())
    if (len(rows) != 448 or [key(r) for r in rows] != expected or
            design.digest(json.dumps(sorted(design.keys())).encode()) != KEY_HASH):
        raise ValueError("incomplete, duplicate, unsorted or unexpected slots")
    fingerprints = {}
    for r in rows:
        if set(r) != set(COUNTS + CHARACTERS + (
                "panel", "task", "round", "arm", "price", "seconds", "calls")):
            raise ValueError("schema", key(r))
        calls = r["calls"]
        if not isinstance(calls, dict) or not all(isinstance(t, str) and t for t in calls):
            raise ValueError("tool names", key(r))
        integers = [r[k] for k in COUNTS + ("price", "task", "round")]
        integers.extend(calls.values())
        if r["panel"] == "screen-django":
            if any(r[k] is not None for k in CHARACTERS):
                raise ValueError("expected missing characters", key(r))
        else:
            integers.extend(r[k] for k in CHARACTERS)
        if any(type(x) is not int or x < 0 for x in integers):
            raise ValueError("count", key(r))
        if r["of"] == 0 or r["of"] < r["passed"]:
            raise ValueError("grade", key(r))
        if r["tokens"] != sum(r[x] for x in ("input", "output", "cacheRead", "cacheWrite")):
            raise ValueError("tokens", key(r))
        if not isinstance(r["seconds"], str):
            raise ValueError("seconds", key(r))
        seconds = Decimal(r["seconds"])
        if not seconds.is_finite() or seconds < 0:
            raise ValueError("elapsed", key(r))
        task = design.PANELS[r["panel"]][0][r["task"]]
        fp = (task, seconds, r["price"], tuple(sorted(calls.items())),
              tuple(r[x] for x in COUNTS + CHARACTERS))
        if fp in fingerprints:
            raise ValueError("duplicate measurement", fingerprints[fp], key(r))
        fingerprints[fp] = key(r)


def total(group):
    calls = Counter()
    for r in group:
        calls.update(r["calls"])
    result = {k: sum(r[k] for r in group) for k in (
        "input", "output", "cacheRead", "cacheWrite", "tokens", "price",
        "turns", "compactions")}
    result.update(
        n=len(group), requests=sum(calls.values()), calls=dict(calls),
        passes=sum(r["passed"] == r["of"] for r in group),
        seconds=str(sum(Decimal(r["seconds"]) for r in group)),
        menu=dict(Counter(r["tools"] for r in group)),
        turns_match=sum(r["turns"] == sum(r["calls"].values()) + 1 for r in group),
    )
    if result["passes"]:
        result["rate"] = result["requests"] / result["passes"]
    else:
        result["rate"] = None
    if all(r["finalChars"] is not None for r in group):
        for k in CHARACTERS:
            result[k] = sum(r[k] for r in group)
        result["visible"] = result["finalChars"] + result["interimChars"]
    return result


def change(a, b):
    return (b - a) / a if a else None


def changes(a, b):
    ap, bp = a["passes"], b["passes"]
    ar, br = a["requests"], b["requests"]
    result = {k: change(a[k], b[k]) for k in ("requests", "turns", "price", "output")}
    result.update(
        rate=change(ar * bp, br * ap) if ap and bp else None,
        rate_difference=(br * ap - ar * bp) / (ap * bp) if ap and bp else None,
        pass_fraction=(bp - ap) / a["n"],
    )
    if "visible" in a and "visible" in b:
        for k in CHARACTERS + ("visible",):
            result[k] = change(a[k], b[k])
    return result


def summary(pairs):
    totals = [total([pair[i] for pair in pairs]) for i in (0, 1)]
    return {"totals": totals, "changes": changes(*totals)}


def paired(pairs):
    cells = {k: 0 for k in ("00", "01", "10", "11")}
    differences = []
    for pair in pairs:
        cell = "".join("1" if r["passed"] == r["of"] else "0" for r in pair)
        cells[cell] += 1
        if cell == "11":
            a, b = (sum(r["calls"].values()) for r in pair)
            differences.append(b - a)
    return {"cells": cells, "joint_difference": sum(differences),
            "joint_differences": differences}


def interval(values):
    if not values:
        return [None, None]
    values.sort()
    def quantile(i):
        j, remainder = divmod(i * (len(values) - 1), 40)
        if remainder == 0:
            return values[j]
        return values[j] + (values[j+1] - values[j]) * (remainder / 40)
    return [quantile(1), quantile(39)]


def bootstrap(tasks):
    rng = Random(SEED)
    ids = sorted(tasks)
    samples = {k: [] for k in METRICS}
    fields = ("requests", "turns", "price", "output", "passes", "n")
    # Sort task IDs once. All rounds and both arms travel together.
    vectors = {t: tuple(r[k] for r in tasks[t]["totals"] for k in fields)
               for t in ids}
    for _ in range(DRAWS):
        selected = [vectors[rng.choice(ids)] for _ in ids]
        sums = tuple(map(sum, zip(*selected)))
        deltas = changes(dict(zip(fields, sums[:6])), dict(zip(fields, sums[6:])))
        for k in METRICS:
            if deltas[k] is not None:
                samples[k].append(deltas[k])
    return {"intervals": {k: interval(v) for k, v in samples.items()},
            "undefined": {k: DRAWS - len(v) for k, v in samples.items()}}


def exchanges(tasks):
    units = [tasks[t]["totals"] for t in sorted(tasks)]
    magnitudes = []
    for flips in product((0, 1), repeat=len(units)):
        rates = []
        for side in (0, 1):
            group = [pair[f ^ side] for pair, f in zip(units, flips)]
            p = sum(r["passes"] for r in group)
            if p:
                rates.append(Fraction(sum(r["requests"] for r in group), p))
        magnitudes.append(abs(rates[1] - rates[0]) if len(rates) == 2 else None)
    observed = magnitudes[0]
    if observed is None:
        raise ValueError("undefined observed rate")
    extreme = sum(x is None or x >= observed for x in magnitudes)
    return {"count": len(magnitudes), "extreme": extreme, "ties": magnitudes.count(observed),
            "undefined": magnitudes.count(None), "fraction": extreme / len(magnitudes)}


def output(rows):
    rows = list(rows)
    validate(rows)
    lookup = {key(r): r for r in rows}
    results = {}
    for panel, contrasts in PAIRS.items():
        task_names, rounds, _ = design.PANELS[panel]
        for a, b in contrasts:
            name = ":".join((panel, a, b))
            pairs = [(lookup[panel, task, n, a], lookup[panel, task, n, b])
                     for task in range(len(task_names)) for n in range(1, rounds + 1)]
            result = summary(pairs)
            result["paired"] = paired(pairs)
            result["rounds"] = {
                n: summary([pair for pair in pairs if pair[0]["round"] == n])
                for n in range(1, rounds + 1)}
            tasks = result["tasks"] = {}
            drop = result["drop"] = {}
            for task in range(len(task_names)):
                tasks[task] = summary([pair for pair in pairs if pair[0]["task"] == task])
                drop[task] = summary([pair for pair in pairs if pair[0]["task"] != task])
            result["directions"] = {}
            result["drop_range"] = {}
            for k in METRICS:
                values = [s["changes"][k] for s in tasks.values()]
                result["directions"][k] = dict(Counter(
                    "undefined" if x is None else "up" if x > 0 else "down" if x < 0 else "tie"
                    for x in values))
                finite = [s["changes"][k] for s in drop.values() if s["changes"][k] is not None]
                result["drop_range"][k] = [min(finite), max(finite)] if finite else [None, None]
            result.update(bootstrap(tasks))
            if name == PRIMARY:
                result["exchange"] = exchanges(tasks)
            results[name] = result
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    path = Path(__file__).with_name("measurements.jsonl")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if args.fetch:
        if not __debug__:
            raise SystemExit("enable design assertions before fetching")
        hub, github = design.sources()
        for source in (github, hub):
            if rows != from_source(source):
                raise ValueError("measurement mismatch against pinned source")
    print(json.dumps(output(rows), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
