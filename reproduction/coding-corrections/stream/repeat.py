"""Sensitivity to an updated power projection. Require corroborated sleep spans."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clock import decisions, input_groups
from power import Calendar, evaluate, periods
from restarts import analyse, durations


def confirmed(ticks, values):
    Calendar(ticks)
    by = defaultdict(list)
    for t, n in values:
        if type(t) is not int or type(n) is not int or n < 0:
            raise ValueError("duration")
        by[t].append(n)
    return [(i, j) for i, j in periods(ticks, False) if j > i and by[i] == [j - i]]


def evidence(rows, ticks, spans, trim):
    """Directly intersect each screened interval with the complete, disjoint spans."""
    if type(trim) is not int or trim < 0:
        raise ValueError("margin")
    c = Counter()
    for r in rows:
        alarm = r.alarm("first", 300000)
        if r.status != "transport" or alarm is None:
            continue
        c["hits"] += 1
        if not (ticks[0][0] <= r.t and r.e <= ticks[-1][0]):
            c["unknown"] += 1
            continue
        limit = r.end("first")
        remaining = limit - r.f
        during = False
        for a, b in spans:
            lo = a + trim
            hi = b - trim
            remaining -= max(0, min(hi, limit) - max(lo, r.f))
            during |= lo <= alarm < hi
        assert 0 <= remaining <= limit - r.f
        c.update(
            covered=1,
            asleep=during,
            eligible=remaining > 300000,
            active_lead_ms=max(0, remaining - 300000),
            raw_lead_ms=r.s - alarm,
        )
        c["longest_ms"] = max(c["longest_ms"], remaining)
    return c


def repeat(sessions, ticks, values):
    rows = [r for _, seq in sessions for r in seq]
    valid = confirmed(ticks, values)
    first = evaluate(rows, Calendar(ticks))
    return dict(
        agreement=durations(ticks, values),
        matched=len(valid),
        unfiltered={
            k: first[k]
            for k in (
                "timed",
                "covered",
                "known_excluded",
                "hit_n",
                "hit_covered",
                "hit_asleep",
                "known_lead",
                "known_remaining",
                "hit_covered_adjusted",
            )
        },
        starts=analyse(sessions, ticks),
        corroborated={str(t): evidence(rows, ticks, valid, t) for t in (0, 2000)},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("transitions", type=Path)
    p.add_argument("durations", type=Path)
    p.add_argument("inputs", nargs="+")
    args = p.parse_args()
    try:
        out = repeat(
            [(g, list(decisions(v))) for g, v in input_groups(args.inputs)],
            json.loads(args.transitions.read_bytes()),
            json.loads(args.durations.read_bytes()),
        )
    except Exception:
        raise SystemExit("Check events, transitions and durations.") from None
    print(json.dumps(out, indent=1, sort_keys=True))
