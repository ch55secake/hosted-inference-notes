"""Cross-check the windows from the closing launches. Account for pending revisions."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cycles import SELECT, mass, measure, pooled, stable
from progress import mark, prepared
from reader import input_groups


def fixed(rows, result):
    first = rows[result.launch].start
    return bool(first) and all(
        x.ok and not x.edit and first == x.start == x.end
        for x in rows[result.launch : result.after]
    )


def pairings(run, kind):
    def identity(r):
        return r.exact if kind == "exact" else r.command

    items = defaultdict(list)
    for r in run.returns:
        if SELECT[kind](r):
            items[identity(r)].append(r)
    edits = tuple(i for i, x in enumerate(run.rows) if x.edit)
    for group in items.values():
        events = defaultdict(list)
        for r in group:
            events[r.launch].append(r)
        waiting = []
        known = []
        for i in sorted(events):
            parts = events[i]
            if any(t.exit for t in parts):
                waiting.extend(x for x in parts if x.exit)
                continue
            keep = []
            for x in waiting:
                if i < x.after:
                    keep.append(x)
                    continue
                earlier = [a for a in edits if a < x.launch]
                later = [a for a in edits if x.after <= a < i]
                if earlier and later:
                    yield (
                        earlier[-1],
                        x,
                        later,
                        min(parts, key=lambda r: r.after),
                        any(y.after <= earlier[-1] for y in known),
                    )
            waiting = keep
            known.extend(parts)


def tally(run, kind):
    c = Counter()
    targets = defaultdict(set)
    for h, x, edits, y, prior in pairings(run, kind):
        c.update(closed=1, first_pending=x.notice, last_pending=y.notice, prior=prior)
        a = fixed(run.rows, x)
        b = fixed(run.rows, y)
        same = [i for i in edits if run.rows[h].paths & run.rows[i].paths]
        continuous = stable(run.rows, h, y.launch)
        involved = range(x.launch, y.launch)
        after = range(x.after, y.launch)
        targets["retrieved"].update(involved)
        targets["react"].update(after)
        targets["edits"].update(edits)
        targets["same_edits"].update(same)

        def edited(r):
            return any(q.edit for q in run.rows[r.launch + 1 : r.after])

        c.update(
            first_cross=edited(x),
            last_cross=edited(y),
            first_wait=x.after - x.launch - 1,
            last_wait=y.after - y.launch - 1,
        )
        for name, yes in (
            ("same", same),
            ("first_fixed", a),
            ("last_fixed", b),
            ("both_fixed", a and b),
            ("continuous", continuous),
            ("strong", prior and a and b and same and continuous),
        ):
            if yes:
                c[name] += 1
                targets[name].update(after)
    sets, truth = measure(run, kind)
    assert (c["closed"], c["prior"], c["continuous"], c["same"]) == (
        truth["closed"],
        truth["prior"],
        truth["stable"],
        truth["same"],
    )
    for name, key in (("retrieved", "closed"), ("react", "after"), ("edits", "repair")):
        assert targets[name] == sets[key]
    return c, targets


def session(pairs):
    out = defaultdict(Counter)
    for run, displays in pairs:
        marks, _ = mark(run, displays)
        residual = (
            marks["inclusive"] - marks["all_error"] - marks["empty"] - marks["flat"]
        )
        for kind in SELECT:
            c, z = tally(run, kind)
            out[kind].update(c)
            if kind == "exact":
                z.update(
                    joint=residual | z["retrieved"],
                    joint_react=residual | z["react"],
                    common=residual & z["retrieved"],
                )
            for k, v in z.items():
                if v:
                    out[kind + "_" + k].update(mass(run.rows, v))
    return dict(out)


def pool(pairs):
    return pooled((g, session(prepared(events, True))) for g, events in pairs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("inputs", nargs="+")
    a = p.parse_args()
    try:
        result = pool(input_groups(a.inputs))
    except Exception:
        raise SystemExit("Invalid input or failed window reconciliation.") from None
    print(json.dumps(result, sort_keys=True, indent=1))
