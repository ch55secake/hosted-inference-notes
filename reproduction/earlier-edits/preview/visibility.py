"""Aggregate proposed patch visibility from the pinned, inert Longtail-SWE inputs."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "transfer")]
from extract import VISIBLE, candidates, extract, render, unique
from normalize import equal_hash, groups, process
from roster import dataset, guard

RULES = {
    "first": ("single", 1),
    "two": ("single", 2),
    "all": ("single", None),
    "merged": ("combined", None),
    "whole": ("whole", None),
    "repeat": ("repeat", 1),
}
WINDOWS = (1, 3, 10)


@dataclass(frozen=True)
class Label:
    submitted: str
    passed: bool
    calls: int


def labels(row, t, seq):
    if seq is None:
        return "grammar"
    if not row["initial_statement_matches_release"]:
        return "release"
    if row["resolved"] not in (0, 1):
        return "grade"
    e = t["evaluation"]
    if not e.get("task_version") or e.get("evaluation_matches_selected") is not True:
        return "selection"
    if not row["model_patch"]:
        return "empty"
    if (
        not equal_hash(row)
        or t["normalization"].get("model_patch_changed_by_redaction") is not False
    ):
        return "identity"
    return Label(row["model_patch"], bool(row["resolved"]), len(seq))


def policies(qs):
    """No outcome information enters the proposal list."""
    opts = {}
    for name, (rule, n) in RULES.items():
        if rule == "repeat":
            prev = set()
            ls = []
            for q in qs:
                if q.single in prev:
                    ls.append((q.step, q.single))
                    break
                prev.add(q.single)
        else:
            ls = list(unique(qs, rule))
        opts[name] = ls[:n]
    return opts


def contrast(ls, label):
    fired = int(bool(ls))
    c = Counter(fired=fired, jobs=len(ls))
    if not isinstance(label, Label):
        c.update(unknown=fired, unknown_jobs=len(ls))
        return c
    match = [i for i, text in ls if text == label.submitted]
    assert len(match) <= 1
    c.update(known=fired, known_jobs=len(ls), solved=fired * label.passed)
    if not match:
        c.update(miss=fired)
        return c
    early = label.calls - match[0] - 1
    assert early >= 0
    c.update(
        hit=1,
        pass_hit=label.passed,
        fail_hit=not label.passed,
        extra=early,
        lead=int(early > 0),
        pass_lead=label.passed and early > 0,
        at3=early >= 3,
        at10=early >= 10,
    )
    for w in WINDOWS:
        c["units_" + str(w)] += min(early, w)
    return c


def file_measures(seq, qs, label):
    if not isinstance(label, Label):
        return Counter()
    raw = label.submitted
    group = extract(raw)
    if not group or raw != render(group):
        return Counter(unsupported=1)
    s = Counter(
        standard=1, new=any(z.mode == "new" for z in group), multiple=len(group) > 1
    )
    atoms = {b for q in qs for b in q.sections}
    full = set(group)
    new = {z for z in full if z.mode == "new"}
    old = full - new
    s.update(
        files=len(full),
        seen=len(full & atoms),
        new_files=len(new),
        seen_new=len(new & atoms),
        all_seen=full <= atoms,
        one_superset=any(full <= set(q.sections) for q in qs),
        only_new=not old,
    )
    if old:
        oldtext = render(x for x in group if x.mode != "new")
        s.update(
            has_existing=1,
            all_old=old <= atoms,
            exact_old=any(q.single == oldtext for q in qs),
            new_missing=bool(new) and old <= atoms and not full <= atoms,
            only_existing=bool(new) and any(q.single == oldtext for q in qs),
        )
    # Separately, count literal presence in any whole successful result, without parsing it.
    returns = [a.result for a in seq if a.passed and a.full and a.matched]
    if old and new:
        s["omitted"] = int(
            any(oldtext in x and any(z.text not in x for z in new) for x in returns)
        )
        s["none_new"] = int(
            any(oldtext in x and all(z.text not in x for z in new) for x in returns)
        )
    return s


def literal(seq, label):
    if not isinstance(label, Label):
        return Counter()
    found = [
        i
        for i, a in enumerate(seq, 1)
        if a.passed and a.full and a.matched and label.submitted in a.result
    ]
    if not found:
        return Counter()
    s = label.calls - found[0] - 1
    return Counter(
        hit=1,
        pass_hit=label.passed,
        lead=s > 0,
        extra=s,
        pass_lead=label.passed and s > 0,
        at3=s >= 3,
        at10=s >= 10,
    )


def one(row, t):
    seq = groups(t)
    stats = Counter(
        attempts=1, calls=t["usage"]["model_calls"], passes=row["resolved"] == 1
    )
    if seq:
        results = [a for a in seq if a.matched and a.passed and a.full]
        stats.update(
            grammar=1,
            displays=any("diff --git " in a.result for a in results),
            marked=any(VISIBLE.search(a.command) for a in results),
        )
    qs = list(candidates(seq or ()))
    options = policies(qs)
    label = labels(row, t, seq)
    known = isinstance(label, Label)
    if known:
        stats.update(
            known=1,
            pass_known=label.passed,
            known_calls=label.calls,
            shown=any("diff --git " in a.result for a in results),
        )
    else:
        stats["skip_" + label] += 1
    stats.update(
        groups=len(qs),
        subs=bool(qs),
        has_new=any(b.mode == "new" for q in qs for b in q.sections),
    )
    out = {
        "scope": stats,
        "files": file_measures(seq, qs, label),
        "literal": literal(seq, label),
    }
    out.update({rule: contrast(ls, label) for rule, ls in options.items()})
    for k in ("first", "two", "all", "whole", "repeat"):
        assert out[k]["hit"] <= out["literal"]["hit"]
    out["scope"].update(
        merge_gain=out["merged"]["hit"] > out["all"]["hit"],
        merge_loss=out["merged"]["hit"] < out["all"]["hit"],
    )
    return out


def totals(rows):
    pooled = defaultdict(Counter)
    by_issue = defaultdict(Counter)
    by_repo = defaultdict(Counter)
    for ident, repo, xx in rows:
        for name, c in xx.items():
            pooled[name].update(c)
            for unit, key in ((by_issue, ident), (by_repo, repo)):
                unit[key][name + "_hit"] += c["hit"]
                unit[key][name + "_lead"] += c["lead"]
                unit[key][name + "_fire"] += c["fired"]
                unit[key][name + "_pass"] += c["pass_hit"]
    for name, c in pooled.items():
        if name in ("scope", "files"):
            continue
        for unit, key in ((by_issue, "issues"), (by_repo, "repos")):
            for metric in ("hit", "lead", "fire", "pass"):
                ns = [k[name + "_" + metric] for k in unit.values()]
                c[key + "_" + metric] = sum(v > 0 for v in ns)
                c[key + "_max_" + metric] = max(ns, default=0)
    pooled["scope"].update(issues=len(by_issue), repos=len(by_repo))
    return {k: dict(v) for k, v in pooled.items()}


def census(source, fold):
    bag = defaultdict(list)
    for panel in dataset(source, fold):
        trials = process(panel)
        if not trials:
            continue
        for (model, index), t in trials.items():
            r = panel[model, index]
            rec = (r["instance_id"], r["repo"], one(r, t))
            bag[model].append(rec)
            bag["both"].append(rec)
    return {m: totals(v) for m, v in bag.items()}


def main():
    guard()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path)
    ap.add_argument("--fold", choices=("dev", "test"))
    args = ap.parse_args()
    if args.fold:
        print(json.dumps(census(args.directory, args.fold), indent=1, sort_keys=True))
    else:
        for f in ("dev", "test"):
            results = census(args.directory, f)
            assert results == json.loads((HERE / (f + ".json")).read_text())
            print(f, "matched", results["both"]["scope"]["attempts"], "attempts")


if __name__ == "__main__":
    main()
