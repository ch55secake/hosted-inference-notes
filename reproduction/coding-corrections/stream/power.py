"""Recompute exposed lead excluding synthetic or supplied sleep intervals."""

from __future__ import annotations

import argparse
import json
import sys
from bisect import bisect_right
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clock import decisions, input_groups


def periods(transitions, extended):
    start = None
    out = []
    for t, key in transitions:
        if key == "Sleep":
            if start is None:
                start = t
        elif start is not None and (
            key == "Wake" or not extended and key == "DarkWake"
        ):
            out.append((start, t))
            start = None
    return out


def union(spans):
    out = []
    for lo, hi in sorted(spans):
        if hi <= lo:
            continue
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(hi, out[-1][1]))
        else:
            out.append((lo, hi))
    return out


class Calendar:
    def __init__(self, ticks, extended=False, pad=0):
        if (
            not ticks
            or any(
                k not in ("Sleep", "Wake", "DarkWake") or type(t) is not int
                for t, k in ticks
            )
            or any(a[0] > b[0] for a, b in zip(ticks, ticks[1:]))
        ):
            raise ValueError("events")
        self.spans = union((a - pad, b + pad) for a, b in periods(ticks, extended))
        self.keys = [a for a, b in self.spans]
        self.first = ticks[0][0]
        self.last = ticks[-1][0]
        self.totals = [0]
        for a, b in self.spans:
            self.totals.append(self.totals[-1] + b - a)

    def cumulative(self, t):
        j = bisect_right(self.keys, t)
        if not j:
            return 0
        a, b = self.spans[j - 1]
        return self.totals[j - 1] + min(t, b) - a

    def lost(self, a, b):
        return self.cumulative(b) - self.cumulative(a)

    def inside(self, a):
        return self.lost(a, a + 1) > 0


def evaluate(rows, cal, delay=300000):
    start = cal.first
    stop = cal.last
    out = Counter()
    leads = []
    for q in rows:
        if not q.valid:
            continue
        full = start <= q.t and q.e <= stop
        sleepy = cal.lost(q.t, q.e)
        out.update(
            timed=1,
            total_ms=q.e - q.t,
            excluded_ms=sleepy,
            covered=full,
            overlap=bool(sleepy),
        )
        if full:
            out.update(covered_ms=q.e - q.t, known_excluded=sleepy)
        if q.status == "transport":
            out.update(
                transport=1,
                transport_ms=q.e - q.t,
                transport_excluded=sleepy,
                transport_covered=full,
            )
        alarm = q.alarm("first", delay)
        if alarm is None:
            continue
        limit = q.end("first")
        hit = q.status == "transport"
        lost = cal.lost(q.f, limit)
        retained = limit - q.f - lost
        after = cal.lost(alarm, q.s)
        during = cal.inside(alarm)
        lead = q.s - alarm
        corrected = retained > delay
        prefix = "hit_" if hit else "other_"
        any_sleep = cal.lost(q.f, q.s) > 0
        out.update(
            {
                prefix + k: v
                for k, v in dict(
                    n=1,
                    covered=full,
                    asleep=during,
                    lead=lead,
                    exclusion=after,
                    adjusted=corrected,
                    covered_adjusted=full and corrected,
                    uncovered=not full,
                    overlap=any_sleep,
                    mostly=2 * after >= lead,
                    remaining=max(0, retained - delay),
                    remaining100=max(0, retained - 100000),
                    under60=retained < 60000,
                    under30=retained < 30000,
                    awake_at_alarm=not during,
                    awake_remaining=lead - after,
                    timeout=q.timed_out,
                ).items()
            }
        )
        if hit:
            leads.append(retained)
            if full:
                out.update(known_lead=lead, known_remaining=max(0, retained - delay))
            if any_sleep:
                overlaps = [
                    (max(x, q.f), min(y, q.s))
                    for x, y in cal.spans
                    if x < q.s and y > q.f
                ]
                end = overlaps[-1][1]
                out.update(
                    hit_wake_gap=q.s - end,
                    hit_wake_under10=q.s - end <= 10000,
                    hit_wake_under60=q.s - end <= 60000,
                    hit_end_inside=cal.inside(q.s),
                )
    if leads:
        out["median_retained_upper"] = sorted(leads)[len(leads) // 2]
        out["max_retained"] = max(leads)
    return out


def summary(rows, transitions):
    return {
        name: {
            str(pad): evaluate(rows, Calendar(transitions, extended, pad))
            for pad in (-2000, 0, 2000)
        }
        for name, extended in (("short", False), ("extended", True))
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("transitions", type=Path)
    p.add_argument("inputs", nargs="+")
    a = p.parse_args()
    try:
        rows = [q for g, s in input_groups(a.inputs) for q in decisions(s)]
        changes = json.loads(a.transitions.read_bytes())
        out = summary(rows, changes)
    except Exception:
        raise SystemExit("Check input events and transition list.") from None
    print(json.dumps(out, sort_keys=True, indent=1))
