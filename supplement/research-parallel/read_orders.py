"""Exploratory retry-order sensitivity. Never evaluate a command or load grades."""

import argparse
import itertools
import json
import math
from collections import Counter
from pathlib import Path

from counter import (
    HERE,
    SYSTEMS,
    digest,
    identify,
    tasks,
    text_observation,
    without_reasoning,
)

METHODS = ("earlier_trial", "agreement")
FIELDS = ("predictions", "different", "visible_different")
SCALE = math.factorial(5)


def project(steps):
    events = []
    for step in steps:
        calls = [
            c for c in step.get("tool_calls") or [] if c.get("function_name") == "Read"
        ]
        results = (step.get("observation") or {}).get("results") or []
        for call in calls:
            args = call.get("arguments")
            if not args or not isinstance(args, dict):
                continue
            answers = [
                r
                for r in results
                if r.get("source_call_id") == call.get("tool_call_id")
            ]
            result = answers[0] if len(answers) == 1 else None
            content = (result or {}).get("content")
            events.append(
                (
                    digest(args),
                    text_observation(result),
                    digest(content) if isinstance(content, str) else None,
                )
            )
    return events


def counts(trials):
    s = {m: Counter() for m in METHODS}
    history = {}
    for events in trials:
        completed = {}
        for key, observed, content in events:
            old = history.get(key, [])
            if old:
                for m in METHODS:
                    if m == "agreement" and (
                        len(old) < 2 or any(v != old[-1] for v in old)
                    ):
                        continue
                    s[m]["predictions"] += 1
                    s[m]["different"] += old[-1] != observed
                    s[m]["visible_different"] += (
                        content is not None and old[-1][0] != content
                    )
            if observed is not None:
                completed[key] = observed
        for key, observation in completed.items():
            history.setdefault(key, []).append(observation)
    return s


def summary(trials, record):
    assert len(trials) == record["consistent"] if "consistent" in record else not trials
    permutations = [counts(p) for p in itertools.permutations(trials)]
    out = {}
    for m in METHODS:

        def profile(k, m=m):
            values = [p[m][k] for p in permutations]
            return {
                "lexical": values[0],
                "min": min(values),
                "max": max(values),
                "sum_120": sum(values) * (SCALE // len(values)),
            }

        out[m] = {k: profile(k) for k in FIELDS}
    return out


def aggregate(data):
    totals = {}
    for model in SYSTEMS:
        subset = [v for v in data if v["model"] == model]
        totals[model] = {}
        for m in METHODS:
            t = {}
            for field in FIELDS:
                values = [item["counts"][m][field] for item in subset]
                t[field] = {
                    k: sum(v[k] for v in values) for k in ("lexical", "min", "max")
                }
                t[field]["mean"] = sum(v["sum_120"] for v in values) / SCALE
                t[field]["tasks_always_positive"] = sum(v["min"] > 0 for v in values)
                t[field]["tasks_ever_positive"] = sum(v["max"] > 0 for v in values)
            totals[model][m] = t
    return totals


def verify(data):
    ledger = list(map(json.loads, (HERE / "test.jsonl").read_bytes().splitlines()))
    for cell, base in zip(data, ledger, strict=True):
        assert (cell["model"], cell["rank"]) == (base["model"], base["rank"])
        for m in METHODS:
            for field in FIELDS:
                values = cell["counts"][m][field]
                key = m if field == "predictions" else m + "_" + field
                assert values["lexical"] == base["strict"].get(key, 0)
                assert values["min"] <= values["lexical"] <= values["max"]
                assert (
                    SCALE * values["min"] <= values["sum_120"] <= SCALE * values["max"]
                )


def calculate(root):
    ledger = list(map(json.loads, (HERE / "test.jsonl").read_bytes().splitlines()))
    schedule = tasks("test")
    lookup = json.loads((root / "test-map.json").read_bytes())
    data = []
    for model in SYSTEMS:
        by_task = {k: [] for k in schedule}
        files = sorted((root / "atif/test" / model).glob("*.json"))
        for f in files:
            obj = json.loads(f.read_bytes(), object_hook=without_reasoning)
            label, steps = identify(obj, model)
            if label == "consistent":
                by_task[lookup[f.stem]].append(project(steps))
        for rank, task in enumerate(schedule, 1):
            base = ledger[len(data)]
            cell = summary(by_task[task], base["counts"])
            data.append({"model": model, "rank": rank, "counts": cell})
    verify(data)
    return {"cases": data, "totals": aggregate(data)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    print(json.dumps(calculate(args.root), sort_keys=True, separators=(",", ":")))
