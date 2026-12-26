"""Sharp coordinatewise bounds in the serialized file-generation model."""

from dataclasses import dataclass

BOUNDED, WHOLE, TO_END = 1, 2, 3
ARMS = (
    "literal",
    "whole",
    "single",
    "union",
    "over_literal",
    "over_whole",
    "over_single",
)
WEIGHTS = ("hits", "bytes", "nonblank", "multi")
METRICS = tuple(f"{arm}_{weight}" for weight in WEIGHTS for arm in ARMS)
ZERO = (0,) * len(METRICS)
UNION = METRICS.index("union_hits")


@dataclass(frozen=True, slots=True)
class Event:
    gap: int  # a possible change between the preceding observation and this one
    lo: int
    hi: int
    kind: int
    floor: int  # start strictly after the last incompatible earlier observation
    size: int  # UTF-8 bytes of the complete tool response
    ink: int  # at least one nonblank payload row


def thresholds(trace):
    """Latest epoch start allowing a hit, ignoring compatibility. Zero based."""
    recent = {}
    result = []
    for j, q in enumerate(trace):
        literal = whole = single = union = -1
        if q.kind == BOUNDED:
            for i in range(j):
                p = trace[i]
                if p.lo <= q.lo and p.hi >= q.hi:
                    single = i
                    if p.kind == WHOLE:
                        whole = i
                    if p.kind == BOUNDED and p.lo == q.lo and p.hi == q.hi:
                        literal = i
            whole = max(whole, literal)
            union = min(recent.get(n, -1) for n in range(q.lo, q.hi + 1))
            assert literal <= whole <= single <= union < j
        result.append((literal, whole, single, union))
        for n in range(q.lo, q.hi + 1):
            recent[n] = j
    return result


def reward(event, cutoffs, start):
    if cutoffs[3] < start:
        return ZERO
    hits = tuple(int(start <= k) for k in cutoffs)
    gains = tuple(hits[3] - x for x in hits[:3])
    return tuple(
        weight * x
        for weight in (1, event.size, event.ink, int(event.lo < event.hi))
        for x in hits + gains
    )


def plus(a, b):
    return tuple(x + y for x, y in zip(a, b, strict=True))


def bounds(trace):
    """Min and max per coordinate, plus union hits at each exact cut count.

    Endpoints of different coordinates may have different witnesses.
    A paired gain always uses the very same cuts for the two policies.
    """
    limits = thresholds(trace)
    m = len(trace)
    low = [None] * (m + 1)
    high = [None] * (m + 1)
    costs = [{} for _ in range(m + 1)]
    low[0] = high[0] = ZERO
    costs[0][0] = (0, 0)
    for start in range(m):
        if low[start] is None:
            continue
        total = ZERO
        for j in range(start, m):
            q = trace[j]
            if q.floor > start:
                break
            if limits[j][3] >= start:
                total = plus(total, reward(q, limits[j], start))
            end = j + 1
            if end < m and not trace[end].gap:
                continue
            a, b = plus(low[start], total), plus(high[start], total)
            if low[end] is None:
                low[end], high[end] = a, b
            else:
                low[end] = tuple(map(min, a, low[end]))
                high[end] = tuple(map(max, b, high[end]))
            for cuts, (lo, hi) in costs[start].items():
                k = cuts + int(start > 0)
                small, large = lo + total[UNION], hi + total[UNION]
                left, right = costs[end].get(k, (small, large))
                costs[end][k] = (min(left, small), max(right, large))
    if low[m] is None:
        raise ValueError("No compatible generation history in this file segment")
    return low[m], high[m], costs[m]


def split_all(trace):
    """The executable conservative control, conditional on serialized actions."""
    start = 0
    total = ZERO
    for j, (q, limits) in enumerate(zip(trace, thresholds(trace), strict=True)):
        if q.gap:
            start = j
        if start < q.floor:
            raise ValueError("Observations disagree inside a read-only run")
        if start <= limits[3]:
            total = plus(total, reward(q, limits, start))
    return total
