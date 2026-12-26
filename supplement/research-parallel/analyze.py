"""Validate and summarize text-free task-level observations using the fixed plan."""

import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path
from statistics import median

from counter import N_TASKS, PREDICTORS, PROFILES, SYSTEMS

BOOTSTRAPS = 10_000
SEED = 261239
COUNTS = {"scheduled", "missing", "invalid", "consistent", "other_with_target", "other"}
SERIES = {
    "extra_per_100_tools": ("extra", "tools"),
    "direct_per_100_tools": ("direct", "tools"),
    "extended_per_100_tools": ("extended", "tools"),
    "small_per_100_tools": ("small", "tools"),
    "unflagged_per_100_tools": ("unflagged", "tools"),
    "direct_per_100_shell": ("direct", "shell"),
    "percent_trials_direct": ("direct_trials", "trials"),
}
KEYS = (
    "trials",
    "tools",
    "shell",
    "read_calls",
    "text_results",
    "direct",
    "direct_trials",
    "extended",
    "extended_trials",
    "cd_and",
    "cd_sequence",
    "body_bytes",
    "input_bytes",
    "changed_bytes",
    "body_hits",
    "command_hits",
    "small",
    "continued",
    "append",
    "unflagged",
    "flagged_error",
    "missing_result",
    *(
        k + s
        for k in PREDICTORS
        for s in ("", "_different", "_unverifiable", "_visible_different", "_no_reply")
    ),
)


def ratio(a, b):
    return 100 * a / b if b else None


def validate(v, keys):
    assert set(v) <= set(keys)
    assert all(type(x) is int and x >= 0 for x in v.values())


def verify(entry):
    assert set(entry) == {"model", "rank", "inputs_sha256", "counts", *PROFILES}
    assert re.fullmatch("[a-f0-9]{64}", entry["inputs_sha256"])
    obs = Counter(entry["counts"])
    validate(obs, COUNTS)
    assert obs["scheduled"] == 5 and sum(obs.values()) == 10
    for profile in PROFILES:
        s = Counter(entry[profile])
        validate(s, KEYS)
        assert s["trials"] == obs["consistent"] + (
            obs["other_with_target"] if profile != "strict" else 0
        )
        assert s["direct_trials"] <= s["extended_trials"] <= s["trials"]
        assert (
            s["direct_trials"]
            <= s["direct"]
            <= s["extended"]
            <= s["shell"]
            <= s["tools"]
        )
        assert s["extended_trials"] <= s["extended"]
        assert s["direct"] == s["unflagged"] + s["flagged_error"] + s["missing_result"]
        assert s["extended"] == s["direct"] + s["cd_and"] + s["cd_sequence"]
        assert s["command_hits"] <= s["body_hits"] <= s["direct"]
        assert (
            s["body_bytes"] <= s["input_bytes"]
            and s["body_bytes"] <= s["changed_bytes"]
        )
        assert s["direct"] <= s["body_bytes"] <= 65536 * s["direct"]
        assert max(s["continued"], s["append"], s["small"]) <= s["direct"]
        assert s["text_results"] <= s["read_calls"] <= s["tools"] - s["shell"]
        assert s["agreement"] <= s["earlier_trial"]
        for name in PREDICTORS:
            assert (
                s[name + "_unverifiable"]
                <= s[name + "_different"]
                <= s[name]
                <= s["read_calls"]
            )
            assert (
                s[name + "_no_reply"] + s[name + "_visible_different"]
                <= s[name + "_different"]
            )
    primary = Counter(entry["strict"])
    wider = Counter(entry["with_target_steps"])
    for k in ("direct", "tools", "shell", "trials", "read_calls"):
        assert primary[k] <= wider[k]


def resample(rows):
    fields = tuple(dict.fromkeys(k for pair in SERIES.values() for k in pair))
    columns = {k: i for i, k in enumerate(fields)}
    vectors = [tuple(v[k] for k in fields) for v in rows]
    gen = random.Random(SEED)
    draws = {k: [] for k in SERIES}
    for _ in range(BOOTSTRAPS):
        sample = gen.choices(vectors, k=len(vectors))
        totals = list(map(sum, zip(*sample, strict=True)))
        for name, (left, right) in SERIES.items():
            v = ratio(totals[columns[left]], totals[columns[right]])
            if v is not None:
                draws[name].append(v)
    results = {}
    for name, (left, right) in SERIES.items():
        numbers = sorted(draws[name])
        results[name] = {
            "value": ratio(sum(v[left] for v in rows), sum(v[right] for v in rows)),
            "interval95": [numbers[249], numbers[9749]]
            if len(numbers) == BOOTSTRAPS
            else None,
            "undefined_draws": BOOTSTRAPS - len(numbers),
        }
    return results


def report(entries, profile):
    rows = [Counter(v[profile]) for v in entries]
    totals = Counter(dict.fromkeys(KEYS, 0))
    task_ratios = []
    for r in rows:
        r["extra"] = r["direct"] - r["body_hits"]
        totals.update(r)
        if r["tools"]:
            task_ratios.append(ratio(r["direct"], r["tools"]))
    return {
        "totals": dict(totals),
        "task_count_with_tools": len(task_ratios),
        "tasks_with_direct": sum(v["direct"] > 0 for v in rows),
        "tasks_with_extended": sum(v["extended"] > 0 for v in rows),
        "median_task_direct_rate": median(task_ratios) if task_ratios else None,
        "max_task_share_of_direct": ratio(
            max(v["direct"] for v in rows), totals["direct"]
        ),
        "mean_direct_per_trial": totals["direct"] / totals["trials"]
        if totals["trials"]
        else None,
        "added_command_bytes": totals["changed_bytes"] - totals["input_bytes"],
        "coverage": resample(rows),
    }


def summarize(entries, split):
    count = N_TASKS[split]
    required = [(m, n) for m in SYSTEMS for n in range(1, count + 1)]
    assert [(e["model"], e["rank"]) for e in entries] == required
    for entry in entries:
        verify(entry)
    out = {
        "split": split,
        "tasks": count,
        "seed": SEED,
        "draws": BOOTSTRAPS,
        "models": {},
    }
    for m in SYSTEMS:
        group = [e for e in entries if e["model"] == m]
        counts = Counter(dict.fromkeys(COUNTS, 0))
        for cell in group:
            counts.update(cell["counts"])
        out["models"][m] = {
            "counts": dict(counts),
            **{p: report(group, p) for p in PROFILES},
        }
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger", type=Path)
    p.add_argument("split", choices=N_TASKS)
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    records = list(map(json.loads, args.ledger.read_bytes().splitlines()))
    print(
        json.dumps(
            summarize(records, args.split), indent=2, sort_keys=True, allow_nan=False
        )
    )
