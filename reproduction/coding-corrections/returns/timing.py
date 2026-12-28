"""Which intervening edits and assistant decisions postdate a recorded build?"""

from __future__ import annotations

import argparse
import json
import posixpath as posix
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "flow")]
from audit import location
from ledger import MS, get_tools, pooled, valid
from reader import readclock, stream

MARGINS = (0, 100, 1000, 2000)


def edit(ev, root):
    (part,) = get_tools(ev["parts"])
    t = part.get("time") or {}
    a, b = t.get("ran"), t.get("completed")
    files = (part["state"].get("metadata") or {}).get("files") or []
    inside = any(location(q.get("file"), root) == "inside" for q in files)
    outside = bool(files) and all(
        location(q.get("file"), root) == "outside" for q in files
    )
    wd = ev.get("wd") or ""
    names = [q.get("file") for q in files]
    paths = [
        posix.normpath(posix.join(wd, n))
        if n and isinstance(n, str) and (posix.isabs(n) or posix.isabs(wd))
        else None
        for n in names
    ]
    local = [location(n, root) for n in paths]
    return (
        a,
        b,
        t.get("created"),
        inside,
        outside,
        "inside" in local,
        bool(local) and all(v == "inside" for v in local),
        bool(local) and all(v == "outside" for v in local),
        any(location(n, root) == "relative" for n in names),
    )


def profile(j, b, cross, rows, run, report, other, sets):
    r = j.task
    t = b["started_ns"] + b["total_ns"]
    wait = j.ready * MS - t
    c = Counter(
        n=1,
        delay_ns=wait,
        over_100ms=wait > 100 * MS,
        over_1s=wait > 1000 * MS,
        over_5s=wait > 5000 * MS,
        over_30s=wait > 30000 * MS,
        positive=wait > 0,
        pass_exit=r.exit == 0,
        newer=other,
        report=report,
        no_newer=report and not other,
        alone=run.rows[r.launch].tools == 1,
    )
    edits = {i: edit(rows[i], b["root"]) for i in cross}
    allclock = all(
        valid(a) and valid(z) and j.at <= a <= z <= j.ready
        for a, z, *_ in edits.values()
    )
    c["ordered"] = int(allclock)
    during = range(r.launch + 1, r.after)
    clocks = {i: readclock(rows[i]["message"]) for i in during}
    c["between"] = len(during)
    c["ordered_decisions"] = sum(bool(v) for v in clocks.values())

    def after(value, gap):
        return valid(value) and t + gap * MS < value * MS

    for margin in MARGINS:

        def record(**kw):
            for k, v in kw.items():
                c[k + "_" + str(margin)] = int(v)

        earlier = {i for i, v in clocks.items() if v and after(v[0], margin)}
        eligible = {i for i, v in clocks.items() if v and after(v[1], margin)}
        record(
            another=bool(earlier),
            calls=len(earlier),
            another_token=bool(eligible),
            token_calls=len(eligible),
            edit_created=bool(earlier.intersection(edits)),
            edit_token=bool(eligible.intersection(edits)),
        )
        for name, x in (
            ("all", True),
            ("zero", not r.exit),
            ("nonzero", r.exit),
            ("crossing", bool(edits)),
            ("pass_cross", edits and not r.exit),
        ):
            if x and earlier:
                sets[name + "_" + str(margin)].update(earlier)
        if not edits or not allclock:
            continue
        late = {i for i, (a, *rest) in edits.items() if after(a, margin)}
        inside = {i for i in late if edits[i][3]}
        outside = {i for i in late if edits[i][4]}
        first = cross[0]
        last = cross[-1]
        record(
            before_first=first in late,
            last_absolute=last in late and edits[last][3],
            last_relative=last in late and edits[last][8],
            last_inside=last in late and edits[last][5],
            last_all_inside=last in late and edits[last][6],
            last_outside=last in late and edits[last][7],
            no_newer_inside=last in late and edits[last][5] and report and not other,
            last_in_flight=bool(
                last in late and clocks[last] and clocks[last][0] * MS < t
            ),
            last_message=last in late and last in earlier,
            last_token=last in late and last in eligible,
            last_tool=last in late and after(edits[last][2], margin),
            last_tool_clock=last in late and valid(edits[last][2]),
            before_last=last in late,
            later_than_last=t > (edits[last][1] + margin) * MS,
            any_later=bool(late),
            edits_after=len(late),
            inside=bool(inside),
            outside=bool(outside),
            inside_created=bool(earlier & inside),
            tool_created=any(after(edits[i][2], margin) for i in edits),
            started_before_message=bool(earlier & late),
            unchallenged=report and not other and bool(late),
            unchallenged_inside=report and not other and bool(inside),
            after_inflight=any(
                clocks[i] and clocks[i][0] * MS <= t and i in late for i in edits
            ),
        )
    return c


def reduced(run, rows, pairs):
    edits = [i for i, q in enumerate(run.rows) if q.edit]
    stop = bool(run.rows and run.rows[-1].report)
    out = defaultdict(Counter)
    unique = defaultdict(set)
    report_marks = set()
    for job, row, m in pairs:
        r = job.task
        extra = [i for i in edits if r.launch < i < r.after]
        kind = "zero" if r.exit == 0 else "nonzero"
        names = ["async" if r.notice else "foreground"]
        if r.notice:
            names.append(kind)
            if extra:
                names.extend(("cross", "cross_" + kind))
        for tag in names:
            out["join_" + tag].update(m | Counter(n=1))
        if not m["linked"]:
            continue
        newer = bool(extra) and any(
            v.task.launch > extra[-1] and v.task.exit == 0 for v, _, _ in pairs
        )
        sets = defaultdict(set)
        counts = profile(job, row, extra, rows, run, stop, newer, sets)
        for name in names:
            out["linked_" + name].update(counts)
            if m["confirmed"]:
                out["confirmed_" + name].update(counts)
        if r.notice:
            for k, indices in sets.items():
                unique["linked_" + k].update(indices)
                if m["confirmed"]:
                    unique["confirmed_" + k].update(indices)
        if r.notice and extra and not r.exit and stop:
            for tier in ("linked", "confirmed"):
                if not m[tier]:
                    continue
                for tag, condition in (
                    ("any", True),
                    ("before", counts["before_last_1000"]),
                    ("before_inside", counts["inside_1000"]),
                    ("without_newer", not newer),
                    ("both", counts["unchallenged_1000"]),
                    ("both_inside", counts["unchallenged_inside_1000"]),
                    ("both_local", counts["no_newer_inside_1000"]),
                ):
                    if condition:
                        report_marks.add(tier + "_" + tag)
    if report_marks:
        out["reports"].update(report_marks)
    for k, indices in unique.items():
        for i in indices:
            out["union_" + k].update(run.rows[i].amounts())
    return out


def reduce(groups, nearby):
    return pooled(groups, nearby, reduced)


def in_memory(records):
    def near(at):
        return (q for q in records if abs(q["started_ns"] - at * MS) <= 32000 * MS)

    return near


def cli():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--analysis", choices=("timing", "evidence", "extra"), default="timing"
    )
    p.add_argument("builds", type=Path)
    p.add_argument("events", nargs="+")
    args = p.parse_args()
    try:
        data = list(stream(args.builds))
        events = [arg.split("=", 1) for arg in args.events]
        groups = [((i, g), stream(path)) for i, (g, path) in enumerate(events)]
        op = reduce
        if args.analysis == "evidence":
            from contrasts import reduce as contrast

            op = contrast
        elif args.analysis == "extra":
            from resume import extra

            op = extra
        totals = op(groups, in_memory(data))
    except Exception:
        raise SystemExit("Check session and build projections.") from None
    print(json.dumps(totals, indent=1, sort_keys=True))


if __name__ == "__main__":
    cli()
