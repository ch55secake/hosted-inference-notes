"""Observed native patches between a shell launch and its linked notice."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "flow")]
from pending import Pending
from reader import build, get_tools, input_groups, label, project, shell
from versions import fixed


def batches(events):
    group = []
    for ev in events:
        if ev["kind"] == "assistant":
            group.append(ev)
            if not project(ev).report:
                continue
        elif ev["kind"] == "notice" and ev["metadata"].get("source") == "shell":
            group.append(ev)
            continue
        if group:
            yield group
        group = []
    if group:
        yield group


def batch(events):
    history = build(events, True)
    pending = {}
    tracker = Pending()
    seen = []
    matched = []
    for ev in events:
        if ev["kind"] == "assistant":
            if project(ev).edit:
                tracker.changed()
            for p in get_tools(ev["parts"]):
                result = shell(p, len(seen))
                if result and result[0] and result[1].standard:
                    tracker.started(result[0])
                    pending[result[0]] = (p, result[1])
            seen.append(ev)
        else:
            m = ev["metadata"]
            advisory = tracker.finished(m.get("shellID"))
            old = pending.pop(m.get("shellID"), None)
            if (
                not old
                or m.get("state") != "completed"
                or type(m.get("exit")) is not int
            ):
                continue
            p, q = old
            matched.append((p, q, ev.get("created"), advisory))
    jobs = [q for q in history.returns if q.notice and q.standard]
    assert len(jobs) == len(matched)
    ok = [q for q in history.returns if q.standard and q.exit == 0]
    edits = [j for j, x in enumerate(history.rows) if x.edit]
    report = bool(history.rows and history.rows[-1].report)
    group = defaultdict(Counter)
    top = set()

    def add(key, c):
        group[key].update(c)
        top.add(key)

    for (p, x, t, advisory), r in zip(matched, jobs, strict=True):
        assert x.launch == r.launch and x.exact == r.exact and r.after > x.launch
        i = r.launch
        row = history.rows[i]
        prev = [j for j in edits if j < i]
        crossed = [j for j in edits if i < j < r.after]
        assert advisory == ("intervening edit" if crossed else "no edit observed")
        rest = [j for j in edits if j >= r.after]
        burst = history.rows[i : r.after]
        clean = fixed(history.rows, r)
        known = bool(row.start and burst[-1].end)
        equal = known and row.start == burst[-1].end
        c = Counter(
            n=1,
            pass_exit=r.exit == 0,
            cross=bool(crossed),
            alone=row.tools == 1,
            actions=row.tools,
            wait=r.after - i - 1,
            patches=len(crossed),
            earlier=bool(prev),
            later=bool(rest),
            report=report,
            fixed=clean,
            known=known,
            equal=equal,
            changed=known and not equal,
            rerun=any(z.launch >= r.after and z.exact == r.exact for z in ok),
        )
        if crossed:
            paths = {p for j in crossed for p in history.rows[j].paths}
            prior = {p for j in prev for p in history.rows[j].paths}
            command = p["state"]["input"]["command"]
            try:
                explicit = {label(u) for u in shlex.split(command) if u.startswith("/")}
            except ValueError:
                explicit = set()
            latest = crossed[-1]
            fresh = [z for z in ok if z.launch > latest]
            q = get_tools(seen[latest]["parts"])[0]
            a = (p.get("time") or {}).get("completed")
            b = (q.get("time") or {}).get("ran")
            h = (q.get("time") or {}).get("completed")
            order = all(type(v) is int for v in (a, b, h, t)) and 0 < a <= b <= h <= t
            c.update(
                clock=order,
                gap1=order and t - h >= 1000,
                gap5=order and t - h >= 5000,
                absolute=bool(paths & explicit),
                same=bool(prev and paths & history.rows[prev[-1]].paths),
                any_prior=bool(prior & paths),
                after_pass=bool(fresh),
                after_same=any(z.exact == r.exact for z in fresh),
                after_command=any(z.command == r.command for z in fresh),
                to_report=report and not fresh,
                unchallenged=report and not fresh and not rest,
            )
        for key, flag in (
            ("all", True),
            ("zero", r.exit == 0),
            ("nonzero", r.exit != 0),
            ("overlap", crossed),
            ("overlap_zero", crossed and r.exit == 0),
            ("overlap_nonzero", crossed and r.exit != 0),
            ("clean_zero", clean and r.exit == 0),
        ):
            if flag:
                add(key, c)
    group["scope"].update(
        n=len(seen),
        reports=report,
        post=report and "overlap_zero" in top,
        open_report=bool(group.get("overlap_zero", {}).get("to_report")),
        last_report=bool(group.get("overlap_zero", {}).get("unchallenged")),
        eligible=bool(jobs),
        groups=bool(seen),
    )
    for k in top:
        group[k].update(groups=1, reports=report)
    return group


def session(events):
    d = defaultdict(Counter)
    for group in batches(events):
        for k, v in batch(group).items():
            d[k].update(v)
    return dict(d)


def total(entries):
    out = defaultdict(Counter)
    projects = defaultdict(set)
    by = defaultdict(Counter)
    for g, row in entries:
        for k, v in row.items():
            out[k].update(v)
            if v["n"]:
                out[k].update(sessions=1)
                projects[k].add(g)
                by[k][g] += v["n"]
    for k in projects:
        out[k].update(projects=len(projects[k]), max_project=max(by[k].values()))
    return dict(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("files", nargs="+")
    a = p.parse_args()
    try:
        result = total((g, session(s)) for g, s in input_groups(a.files))
    except Exception:
        raise SystemExit("Check the supplied local events.") from None
    print(json.dumps(result, sort_keys=True, indent=1))
