"""Post-edit failure windows and unions. A successful tool may have a nonzero exit."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reader import input_groups, runs

SELECT = {
    "exact": lambda x: x.standard,
    "command": lambda x: x.standard,
    "wide": lambda x: x.broad,
    "shell": lambda x: True,
}
BASE = (
    "failed",
    "following",
    "tail",
    "closed",
    "opening",
    "after",
    "repair",
    "alone",
    "same",
    "repeat",
    "repeat_fix",
    "stable",
    "prior",
    "regression",
    "clean",
    "loose",
    "any_pass",
    "unclosed",
)


def stable(steps, lo, hi):
    last = None
    for q in steps[lo : hi + 1]:
        if (
            not q.ok
            or not q.start
            or not q.end
            or last
            and last != q.start
            or q.changed() != q.edit
        ):
            return False
        last = q.end
    return True


def measure(run, kind):
    rows = run.rows
    key = (lambda r: r.exact) if kind == "exact" else (lambda r: r.command)
    ts = [q for q in run.returns if SELECT[kind](q)]
    edits = [i for i, q in enumerate(rows) if q.edit]
    end = len(rows) - int(bool(rows) and rows[-1].report)
    sets = {name: set() for name in BASE}
    count = Counter(
        returns=len(ts),
        zero=sum(q.exit == 0 for q in ts),
        nz=sum(q.exit != 0 for q in ts),
        red=sum(q.red for q in ts),
        disagree=sum(q.red and q.exit == 0 for q in ts),
    )

    def clean(q):
        return q.exit == 0 and all(
            x.exit == 0 for x in ts if x.launch == q.launch and key(x) == key(q)
        )

    good = [x for x in ts if clean(x)]
    for q in ts:
        if not q.exit:
            continue
        i = q.launch
        sets["failed"].add(i)
        prior = [k for k in edits if k < i]
        if not prior:
            continue
        h = prior[-1]
        count.update(opened=1, deferred=q.notice)
        sets["following"].add(i)
        sets["tail"].update(range(i, end))
        if (
            rows[i].silent
            and rows[i].ok
            and rows[i].tools
            == sum(x.launch == i and x.exit != 0 and not x.notice for x in ts)
        ):
            sets["alone"].add(i)
        late = [k for k in edits if k >= q.after]
        if late:
            count["followed_by_edit"] += 1
        if late:
            first_any = min(
                (x.launch for x in good if x.launch > late[0]), default=None
            )
            if first_any is not None:
                sets["loose"].update(range(i, first_any))
                count["loose"] += 1
        j = min(
            (x.launch for x in good if key(x) == key(q) and x.launch >= q.after),
            default=None,
        )
        if j is None:
            sets["unclosed"].add(i)
            continue
        count["observed_pass"] += 1
        sets["any_pass"].update(range(i, j))
        fixes = [k for k in late if k < j]
        if not fixes:
            count["no_edit"] += 1
            continue
        count["closed"] += 1
        sets["opening"].add(i)
        sets["after"].update(range(q.after, j))
        sets["repair"].update(fixes)
        span = range(i, j)
        sets["closed"].update(span)
        previous_pass = any(x.after <= h and key(x) == key(q) for x in good)
        repeated = [
            x
            for x in ts
            if x.exit and fixes[0] < x.launch < j and x.after <= j and key(x) == key(q)
        ]
        same = any(rows[h].paths & rows[m].paths for m in fixes)
        continuous = stable(rows, h, j)
        lone = i in sets["alone"]
        for name, yes in (
            ("same", same),
            ("repeat", repeated),
            ("repeat_fix", any(x.after <= fixes[-1] for x in repeated)),
            ("prior", previous_pass),
            ("stable", continuous),
            ("clean", lone and continuous),
            ("regression", previous_pass and same and continuous),
        ):
            if yes:
                sets[name].update(span)
                count[name] += 1
    assert sets["opening"] <= sets["following"] <= sets["failed"]
    assert (
        sets["opening"] <= sets["closed"] <= sets["tail"]
        and sets["repair"] <= sets["after"] <= sets["closed"]
    )
    assert (
        sets["closed"] <= sets["any_pass"]
        and sets["repeat_fix"] <= sets["repeat"] <= sets["closed"]
    )
    assert count["nz"] + count["zero"] == count["returns"]
    assert (
        count["closed"] + count["no_edit"]
        == count["observed_pass"]
        <= count["opened"]
        <= count["nz"]
    )
    return sets, count


def mass(rows, indices):
    c = Counter()
    for idx in indices:
        c.update(rows[idx].amounts())
    return c


def masks(run):
    selection = {"scope": set(range(len(run.rows)))}
    parts = {"audit": run.audit}
    for kind in SELECT:
        sets, c = measure(run, kind)
        parts[kind] = c
        for name, indices in sets.items():
            selection[kind + "_" + name] = indices
    assert (
        selection["exact_following"]
        <= selection["wide_following"]
        <= selection["shell_following"]
    )
    return parts, selection


def session(series):
    counts = defaultdict(Counter)
    for run in series:
        parts, selection = masks(run)
        for k, q in parts.items():
            counts[k].update(q)
        for k, indices in selection.items():
            if indices:
                counts[k].update(mass(run.rows, indices))
                counts[k]["runs"] += 1
    return dict(counts)


def pooled(series):
    groups = defaultdict(lambda: defaultdict(Counter))
    totals = defaultdict(Counter)
    projects = set()
    mk = set()
    for g, stats in series:
        projects.add(g)
        for k, v in stats.items():
            totals[k].update(v)
            groups[k][g].update(v)
            if v["n"]:
                mk.add(k)
                totals[k]["sessions"] += 1
    for k in mk:
        active = [d for d in groups[k].values() if d["n"]]
        totals[k]["projects"] = len(active)
        for field in ("n", "ms", "generated"):
            totals[k]["largest_" + field] = max(d[field] for d in active)
    if totals["scope"]["n"]:
        assert totals["scope"]["projects"] == len(projects)
    return dict(totals)


def pool(sessions, async_mode=False):
    return pooled((g, session(runs(rows, async_mode))) for g, rows in sessions)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--notices", action="store_true")
    p.add_argument("inputs", nargs="+")
    a = p.parse_args()
    try:
        report = pool(input_groups(a.inputs), a.notices)
    except Exception:
        raise SystemExit(
            "Cannot reduce supplied events. Verify local schema."
        ) from None
    print(json.dumps(report, sort_keys=True, indent=1))
