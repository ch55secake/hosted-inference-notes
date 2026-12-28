"""Clock-only, retrospective alarms. No access to a live client."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "flow")]
from previous import activate

PRIOR = activate()

from observe import get_tools, readclock, tokens
from reader import input_groups

LIMITS = (30, 60, 120, 180, 300, 450, 600, 900)


@dataclass(frozen=True)
class Clock:
    status: str
    t: int
    f: int
    s: int
    e: int
    ran: tuple = ()
    starts: tuple = ()
    ends: tuple = ()
    can_dispatch: bool = True
    timed_out: bool = False
    output: int = 0
    follows: str = "break"

    @property
    def valid(self):
        return (
            all(type(i) is int for i in (self.t, self.f, self.s, self.e))
            and 0 < self.t <= self.f <= self.s <= self.e
        )

    def points(self):
        return (
            [self.t, self.f, self.s, self.e, *self.ran, *self.starts, *self.ends]
            if self.valid
            else []
        )

    def end(self, mode):
        if mode == "complete":
            return self.e
        if mode == "stream":
            return self.s
        if mode in ("first", "reset"):
            if not self.can_dispatch:
                return None
            return min((self.s, *self.ran))
        raise ValueError("rule")

    def alarm(self, mode, delay_ms):
        if not self.valid:
            return None
        stop = self.end(mode)
        if stop is None:
            return None
        start = self.t if mode == "complete" else self.f
        if mode == "reset":
            for x in sorted(self.starts):
                if x > stop:
                    break
                if start + delay_ms < x:
                    return start + delay_ms
                if x > start:
                    start = x
        return start + delay_ms if start + delay_ms < stop else None


def outcome(m):
    er = m.get("error") or {}
    k = er.get("type") if isinstance(er, dict) else "other"
    if er:
        return (
            "transport"
            if k == "provider.transport"
            else "aborted"
            if k == "aborted"
            else "error"
        )
    return "retry" if m.get("retry") else "normal"


def make(ev, after):
    m = ev["message"]
    ts = get_tools(ev["parts"])
    t, f, s, e = readclock(m) or (None,) * 4
    z = tokens(m)
    status = outcome(m)
    ran = []
    starts = []
    ends = []
    decidable = True
    for p in ts:
        timer = p.get("time") or {}
        a = timer.get("created")
        b = timer.get("ran")
        c = timer.get("completed")
        if t is None:
            continue
        for value, items in ((a, starts), (b, ran), (c, ends)):
            if value is not None:
                if type(value) is not int or not t <= value <= e:
                    decidable = False
                else:
                    items.append(value)
        if b is None and (p.get("state") or {}).get("status") != "error":
            decidable = False
    msg = (
        str((m.get("error") or {}).get("message") or "")
        if status == "transport"
        else ""
    )
    timeout = "timed out" in msg.lower()
    return Clock(
        status,
        t,
        f,
        s,
        e,
        tuple(ran),
        tuple(starts),
        tuple(ends),
        decidable,
        timeout,
        z["visible"] + z["reason"],
        after,
    )


def decisions(events):
    prior = None
    for v in events:
        nxt = v if v["kind"] == "assistant" else None
        if prior is not None:
            yield make(prior, outcome(nxt["message"]) if nxt else "break")
        prior = nxt
    if prior is not None:
        yield make(prior, "break")


def extent(intervals, subtract=()):
    changes = Counter()
    for a, b in intervals:
        assert a <= b
        changes[a] += 1
        changes[b] -= 1
    negate = Counter()
    for a, b in subtract:
        assert a <= b
        negate[a] += 1
        negate[b] -= 1
    last = 0
    n = m = span = 0
    for t in sorted(changes.keys() | negate.keys()):
        if n > 0 and not m:
            span += t - last
        n += changes[t]
        m += negate[t]
        last = t
    assert n == m == 0
    return span


def flank(a, b, other):
    """Whole seconds, origin a. Require evidence on both sides of midpoint."""
    c = Counter()
    for t in range(a + 500, b - 499, 1000):
        lo = bisect_left(other, t)
        hi = bisect_right(other, t)
        if lo == 0 or hi >= len(other):
            continue
        delta = max(t - other[lo - 1], other[hi] - t)
        if delta <= 60000:
            c["flanked_60"] += 1
        if delta <= 300000:
            c["flanked_300"] += 1
    return c


def basic(rows):
    out = defaultdict(Counter)
    for g, j, x in rows:
        for k in ("scope", x.status):
            c = out[k]
            c.update(
                calls=1,
                timed=x.valid,
                generated=x.output,
                timeout=x.timed_out,
                any_dispatch=bool(x.ran),
                no_dispatch=not x.ran,
                adjacent=x.follows != "break",
                continues=x.follows == "normal",
                unknown=not x.can_dispatch,
            )
            if x.valid:
                c.update(
                    ms=x.e - x.t,
                    pre=x.f - x.t,
                    stream=x.s - x.f,
                    post=x.e - x.s,
                    capped=min(x.e - x.t, 60000),
                    over30=x.e - x.t > 1800000,
                )
    live = [(x.t, x.e) for g, j, x in rows if x.valid]
    out["scope"].update(
        union_ms=extent(live),
        projects=len({g for g, j, x in rows}),
        sessions=len({j for g, j, x in rows}),
    )
    return dict(out)


def score(rows, mode, sec, detail=False):
    cutoff = sec * 1000
    ok = [(g, j, x, x.alarm(mode, cutoff)) for g, j, x in rows if x.valid]
    alarms = [(g, j, x, a) for g, j, x, a in ok if a is not None]
    yes = [(g, j, x, a) for g, j, x, a in alarms if x.status == "transport"]
    c = Counter(
        eligible=sum(x.end(mode) is not None for g, j, x, a in ok),
        warnings=len(alarms),
        hits=len(yes),
        wrong=len(alarms) - len(yes),
        hit_sessions=len({j for g, j, x, a in yes}),
        hit_groups=len({g for g, j, x, a in yes}),
    )
    for g, j, x, a in alarms:
        c[x.status] += 1
        if x.status == "transport":
            continue
        c.update(
            wrong_ms=x.e - a,
            wrong_generated=x.output,
            wrong_runs_tools=bool(x.ran),
            wrong_normal=x.status == "normal",
        )
    by_group = Counter()
    by_session = Counter()
    spans = []
    for g, j, x, a in yes:
        end = x.s if mode != "complete" else x.e
        available = end - a
        assert available > 0
        c.update(
            lead_ms=available,
            delay_to_stop=x.e - a,
            timeout=x.timed_out,
            continues=x.follows == "normal",
            adjacent=x.follows != "break",
            short_ms=available if x.e - x.t <= 1800000 else 0,
            short=x.e - x.t <= 1800000,
            after_tool=bool(x.ran),
            no_tool=not x.ran,
        )
        by_group[g] += available
        by_session[j] += available
        spans.append((a, end))
    c["max_group"] = max(by_group.values(), default=0)
    c["max_session"] = max(by_session.values(), default=0)
    c["max_lead"] = max((b - a for a, b in spans), default=0)
    if spans:
        leads = sorted(b - a for a, b in spans)
        c["min_lead"] = leads[0]
        c["median_lead_twice"] = round(2 * statistics.median(leads))
    if detail:
        c["union_ms"] = extent(spans)
        # Count only the reduction in occupied time when all tagged tails vanish.
        full = [(x.t, x.e) for g, j, x, a in ok]
        retained = []
        for g, j, x, a in ok:
            if x.status == "transport" and a is not None:
                retained.extend([(x.t, a), (x.s if mode != "complete" else x.e, x.e)])
            else:
                retained.append((x.t, x.e))
        c["uncovered_ms"] = extent(full, retained)
        assert c["uncovered_ms"] <= c["union_ms"] <= c["lead_ms"]
        by_id = defaultdict(list)
        for g, j, x, a in yes:
            by_id[j].append((a, x.e if mode == "complete" else x.s))
        for j, ls in by_id.items():
            other = sorted({t for g, i, x, a in ok if i != j for t in x.points()})
            for a, b in ls:
                c.update(flank(a, b, other))
                c["whole_seconds"] += (b - a) // 1000
        normal = [x.e - x.t for g, j, x, a in ok if x.status == "normal"]
        if normal:
            c["penalty_ms"] = round(statistics.mean(normal) * len(alarms))
    return c


def aggregate(sessions):
    rows = [(g, j, x) for j, (g, v) in enumerate(sessions) for x in v]
    data = basic(rows)
    return dict(
        counts=data,
        deadlines={
            mode: {
                str(sec): score(rows, mode, sec, mode == "first" and sec in (180, 300))
                for sec in LIMITS
            }
            for mode in ("first", "reset", "complete", "stream")
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("inputs", nargs="+")
    arg = p.parse_args()
    try:
        out = aggregate((g, decisions(rows)) for g, rows in input_groups(arg.inputs))
    except Exception:
        raise SystemExit("Invalid local export.") from None
    print(json.dumps(out, sort_keys=True, indent=1))
