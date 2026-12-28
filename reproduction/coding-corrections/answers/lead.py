"""Retrospective preparation clocks, including a simpler start-on-patch baseline."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from previous import activate

PRIOR = activate()

from decisions import first, project
from observe import readclock, stream

DELAYS = (10, 50, 100, 250, 500, 1000)


@dataclass(frozen=True, slots=True)
class Row:
    q: object
    ticks: tuple | None
    created: int | None
    updated: int | None


def read(v):
    q = project(v)
    t = readclock(v["message"])
    for p in v["parts"]:
        if p["type"] == "tool":
            break
        if first([p]) == "final_answer":
            u = p.get("stored") or (None, None)
            assert q.scanned
            return Row(q, t, u[0], u[1])
    assert not q.scanned
    return Row(q, t, None, None)


def runs(events):
    block = []
    for v in events:
        if v["kind"] == "assistant":
            row = read(v)
            block.append(row)
            if not row.q.event.stop:
                continue
        if block:
            yield block
            block = []
    if block:
        yield block


def quantiles(v):
    if not v:
        return {}
    x = sorted(v)
    n = len(v)
    z = Counter(
        n=n,
        negative=sum(t < 0 for t in x),
        zero=x.count(0),
        total=sum(x),
        positive_ms=sum(max(t, 0) for t in v),
        p10=x[(n - 1) // 10],
        median_twice=int(2 * statistics.median(x)),
        p90=x[(n - 1) * 9 // 10],
        maximum=x[-1],
        minimum=x[0],
    )
    for delay in DELAYS:
        z["at_" + str(delay)] = sum(t >= delay for t in x)
        z["benefit_" + str(delay)] = sum(min(delay, max(0, t)) for t in x)
    return z


def segment(rows, counts, samples):
    stop = rows[-1].q.event.stop
    at = rows[-1].ticks[-1] if stop and rows[-1].ticks else None
    pending = None
    seen = set()
    starts = []
    for i, r in enumerate(rows):
        q = r.q
        ev = q.event
        counts["scope"].update(
            n=1,
            reports=ev.stop,
            scanned=q.scanned,
            missed=ev.stop and not q.scanned,
            wrong=q.scanned and not ev.stop,
            after_tool=q.anywhere and not q.scanned,
        )
        if q.scanned:
            if ev.stop and r.ticks:
                t, f, s, e = r.ticks
                values = (r.created, r.updated)
                if all(type(n) is int for n in values):
                    counts["scope"].update(
                        known=1,
                        inside=t <= r.created <= r.updated <= e,
                        between=f <= r.updated <= s,
                        late=r.updated > e,
                    )
                    for k, v in (
                        ("first", e - f),
                        ("new", e - r.created),
                        ("stored", e - r.updated),
                        ("gap", r.updated - r.created),
                        ("stream", s - r.updated),
                    ):
                        samples["all_" + k].append(v)
        if pending is not None and ev.start == pending:
            if q.phase and "text" not in seen:
                starts.append(("text", i, pending, None))
                seen.add("text")
            if q.scanned and "scan" not in seen:
                seen.add("scan")
                starts.append(("scan", i, pending, r.updated))
        if ev.stop:
            continue
        if ev.ok and ev.changed and ev.patch:
            pending = ev.end
            timing = r.ticks[-1] if r.ticks else None
            starts.append(("eager", i + 1, pending, timing))
            if "once" not in seen:
                starts.append(("once", i + 1, pending, timing))
                seen.add("once")
        elif not (pending and ev.ok and ev.start == pending == ev.end):
            pending = None
    for k, j, ref, ts in starts:
        suffix = rows[j:]
        viable = bool(stop) and all(
            r.q.event.start == r.q.event.end == ref for r in suffix
        )
        if k in ("scan", "text"):
            immediate = rows[j].q.event.stop
            viable = viable and immediate
            if viable and rows[j].ticks:
                samples[k + "_first"].append(at - rows[j].ticks[1])
        c = counts[k]
        c.update(
            issued=1,
            stable=viable,
            abandoned=not viable,
            timed=viable and at is not None and type(ts) is int,
        )
        if viable and type(ts) is int and at is not None:
            samples[k + "_lead"].append(at - ts)
    counts["scope"].update(runs=1, edited="once" in seen)


def aggregate(events):
    c = defaultdict(Counter)
    s = defaultdict(list)
    for seq in events:
        for run in runs(seq):
            segment(run, c, s)
    assert (
        c["eager"]["stable"] >= c["once"]["stable"]
        and c["scan"]["stable"] <= c["eager"]["stable"]
    )
    return dict(counts=dict(c), leads={k: quantiles(v) for k, v in s.items()})


def barriers(rows):
    c = Counter()
    kinds = set()
    for row in rows:
        kinds.add((row["case"], row["block"]))
        a, b, d, e, z = row["points"]

        def tc(x):
            return [r for r in (x or {}).get("rows", []) if r[2] == 59]

        def ph(x):
            return [r[3] for r in tc(x)]

        assert len(tc(z)) == 1 and z["e"] is not None
        assert ph(z) == [row["stored"]]
        before = [r for r in (b or {}).get("rows", []) if r[2] == 0]
        item = tc(z)[0]
        c.update(
            n=1,
            clock=b is not None and b["f"] is not None,
            final=row["stored"] == 1,
            placeholder=bool(before),
            blank=b is not None and bool(before) and all(not r[3] for r in before),
            premature=bool(tc(b) or tc(d)),
            at_end=bool(tc(e)),
            same_start=any(r[0] == item[0] for r in before),
            later_update=item[1] > item[0],
            end_visible=bool(tc(e)) and e["s"] is None,
            final_at_end=ph(e) == [1],
        )
    assert len(kinds) == c["n"]
    return c


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--barriers", action="store_true")
    q = p.parse_args()
    try:
        result = (
            barriers(x for f in q.files for x in stream(f))
            if q.barriers
            else aggregate(stream(f) for f in q.files)
        )
    except Exception:
        raise SystemExit("Check local data or barrier projection.") from None
    print(json.dumps(result, sort_keys=True, indent=1))
