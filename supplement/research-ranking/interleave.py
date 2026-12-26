"""Compare five inspection slots at zero, one or selective request cost."""

import json
from random import Random

from estimate import DRAWS, SEED
from verify_ranks import ROOT, packet

RULES = ("lexical", "reader", "mix", "selective")


def concentrated(lexical):
    return sum(abs(x - lexical[0]) <= 5 for x in lexical) >= 3


def interleave(reader, lexical):
    if len(reader) != 5 or len(lexical) != 5:
        raise ValueError("Five rows required")
    if len(set(reader)) != 5 or len(set(lexical)) != 5:
        raise ValueError("Distinct ranks required")
    union = dict.fromkeys(x for pair in zip(reader, lexical) for x in pair)
    return list(union)[:5]


def choose(rule, lexical, ask):
    if rule == "lexical" or (rule == "selective" and concentrated(lexical)):
        return lexical
    if rule == "reader":
        return ask()
    if rule in ("mix", "selective"):
        return interleave(ask(), lexical)
    raise ValueError("Unknown rule")


def measure(issue, rule):
    cell = issue["arms"]["short-scores"]
    requested = []

    def ask():
        requested.append(True)
        return cell["predictions"]["chosen"]

    selection = choose(rule, issue["lexical"], ask)
    assert len(selection) == len(set(selection)) == 5
    n = len(requested)
    assert n <= 1
    return (
        int(bool(issue["gold"].intersection(selection))),
        n,
        n * cell["input"],
        n * cell["output"],
    )


def paired(a, b):
    diff = [p[0] - q[0] for p, q in zip(a, b, strict=True)]
    rng = Random(SEED)
    trials = sorted(sum(rng.choices(diff, k=len(diff))) for _ in range(DRAWS))
    return {
        "wins": diff.count(1),
        "losses": diff.count(-1),
        "pp": 100 * sum(diff) / len(diff),
        "ci": [100 * trials[i] / len(diff) for i in (249, 9749)],
    }


def scores(rows):
    answer = {"n": len(rows)}
    for rule in RULES:
        h, calls, x, y = map(sum, zip(*(measure(r, rule) for r in rows), strict=True))
        answer[rule] = {
            "hits": h,
            "calls": calls,
            "input": x,
            "output": y,
            "units": x + 4 * y,
        }
    return answer


def evaluate(data):
    results = {"all": scores(data)}
    for part in ("earlier", "extra"):
        results[part] = scores([r for r in data if r["part"] == part])
    for flag in (True, False):
        results["clustered" if flag else "dispersed"] = scores(
            [r for r in data if concentrated(r["lexical"]) == flag]
        )
    values = {rule: [measure(r, rule) for r in data] for rule in RULES}
    results["paired"] = {
        a + "-vs-" + b: paired(values[a], values[b])
        for a in ("mix", "selective")
        for b in ("lexical", "reader", "mix")
        if a != b
    }
    return results


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    rows, _ = packet(ROOT / "ranked-7.jsonl")
    print(json.dumps(evaluate(rows), indent=2, sort_keys=True))
