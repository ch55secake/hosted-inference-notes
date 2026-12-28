"""Extend recorded stretches only across normal reports. All other breaks stay."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "flow"), str(HERE.parent / "editions")]
from exposure import total
from ledger import MS, get_tools, pooled, shell
from reader import build, input_groups, readclock


def extended(events):
    group = []
    for ev in events:
        if ev["kind"] == "assistant" or (
            ev["kind"] == "notice" and ev["metadata"].get("source") == "shell"
        ):
            group.append(ev)
        elif group:
            yield group
            group = []
    if group:
        yield group


def review(batch):
    run = build(batch, True)
    rows = run.rows
    pending = {}
    opens = {}
    after = defaultdict(list)
    i = 0
    counts = defaultdict(Counter)
    for ev in batch:
        if ev["kind"] == "notice":
            m = ev["metadata"]
            orig = pending.pop(m.get("shellID"), None)
            after[i].append((orig, m))
            continue
        for t in get_tools(ev["parts"]):
            z = shell(t, i)
            if z and z[0]:
                pending[z[0]] = z[1]
        i += 1
        if rows[i - 1].report:
            opens[i] = list(pending.values())
    n = len(rows)
    observed = [k for k, row in enumerate(rows) if row.report]
    union = set()
    for j, outstanding in opens.items():
        more = j < n
        any_notices = after[j]
        matched = [
            (r, m)
            for r, m in any_notices
            if r and m.get("state") == "completed" and type(m.get("exit")) is int
        ]
        standard = [(r, m) for r, m in matched if r.standard]
        end = next((k + 1 for k in observed if k >= j), n)
        amounts = Counter()
        if more and matched:
            for k in range(j, end):
                if k in union:
                    raise AssertionError("reused position")
                union.add(k)
                amounts.update(rows[k].amounts())
        tally = Counter(
            n=1,
            resumed=more,
            any_note=bool(any_notices),
            pending=len(outstanding),
            checks=sum(q.standard for q in outstanding),
            matches=len(matched),
            matched=bool(matched),
            standard=bool(standard),
            adverse=any(m["exit"] != 0 for _, m in matched),
            continued=more and bool(matched),
            without_note=more and not any_notices,
            note_only=bool(matched) and not more,
            check_again=more and bool(standard),
            check_bad=more and any(m["exit"] != 0 for _, m in standard),
            further_report=more and bool(matched) and rows[end - 1].report,
            immediate_report=more and bool(matched) and rows[j].report,
            tool=more and bool(matched) and amounts["tools"] > 0,
            edit=more and bool(matched) and amounts["edits"] > 0,
        )
        for name, include in (
            ("reports", True),
            ("with_job", bool(outstanding)),
            ("with_check", any(r.standard for r in outstanding)),
            ("alone", not outstanding),
        ):
            if include:
                counts[name].update(tally)
        if amounts:
            counts["continuations"].update(amounts)
            if standard:
                counts["after_check"].update(amounts)
    for q in run.returns:
        if not q.notice:
            continue
        between = [i for i in observed if q.launch < i < q.after]
        edits = [i for i in range(q.launch + 1, q.after) if rows[i].edit]
        c = Counter(
            n=1,
            positive=not q.exit,
            after=bool(between),
            subsequent=bool(between) and q.after < n,
            close=bool(between) and between[-1] + 1 == q.after,
            multiple=len(between) > 1,
            old=not between,
            old_pass=not between and q.exit == 0,
            old_pass_cross=not between and not q.exit and bool(edits),
            cross=bool(edits),
            pass_cross=not q.exit and bool(edits),
        )
        counts["shell"].update(c)
        if q.standard:
            counts["checks"].update(c)
    return counts


def session(events):
    d = defaultdict(Counter)
    for batch in extended(events):
        for k, v in review(batch).items():
            d[k].update(v)
    return dict(d)


def after_reports(run, rows, pairs):
    out = defaultdict(Counter)
    for job, build_row, metrics in pairs:
        r = job.task
        if not r.notice:
            continue
        stops = [i for i in range(r.launch + 1, r.after) if run.rows[i].report]
        label = "across" if stops else "within"
        c = out[label]
        c.update(metrics | Counter(n=1))
        if not stops or not metrics["confirmed"]:
            continue
        end = build_row["started_ns"] + build_row["total_ns"]
        last = readclock(rows[stops[-1]]["message"])
        clocks = [readclock(rows[i]["message"]) for i in range(r.launch + 1, r.after)]
        c.update(
            adverse=r.exit != 0,
            late=end + 1000 * MS < job.ready * MS,
            prior_step=any(v and end + 1000 * MS < v[0] * MS for v in clocks),
            before_report=bool(last and end + 1000 * MS < last[0] * MS),
            during_report=bool(last and last[0] * MS < end < last[-1] * MS),
            before_token=bool(last and end + 1000 * MS < last[1] * MS),
            after_report=bool(last and last[-1] * MS < end),
        )
    return out


def extra(groups, nearby):
    return pooled(groups, nearby, after_reports, extended)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("groups", nargs="+")
    args = p.parse_args()
    print(
        json.dumps(
            total([(g, session(e)) for g, e in input_groups(args.groups)]),
            sort_keys=True,
            indent=1,
        )
    )
