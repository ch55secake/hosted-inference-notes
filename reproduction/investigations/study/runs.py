"""Partition chronological lookup runs, counting whole assistant decisions once."""

from collections import Counter
from itertools import groupby
from dataclasses import dataclass


@dataclass(frozen=True)
class Row:
    lookup: bool
    successor: bool
    size: int | None = None
    duration: int = 0
    generated: int = 0
    tools: int = 0


def pack(sizes, cap):
    """Initial indices of contiguous return groups. Unknown or oversize stands alone."""
    if type(cap) is not int or cap < 0:
        raise ValueError("cap")
    starts = []
    active = None
    for i, v in enumerate(sizes):
        if v is not None and (type(v) is not int or v < 0):
            raise ValueError("nonnegative bytes")
        if v is None or v > cap:
            starts.append(i)
            active = None
        elif active is None or active + v > cap:
            starts.append(i)
            active = v
        else:
            active += v
    return tuple(starts)


def segments(rows):
    start = None
    for j, x in enumerate(rows):
        if x.lookup and x.successor:
            if start is None:
                start = j
        elif start is not None:
            yield start, j
            start = None
    if start is not None:
        yield start, len(rows)


def score(rows, byte=True):
    if rows and rows[-1].successor:
        raise ValueError("missing recipient")
    c = Counter(
        decisions=len(rows),
        lookup=sum(x.lookup for x in rows),
        duration_ms=sum(x.duration for x in rows),
        generated=sum(x.generated for x in rows),
        sessions=1,
    )
    longest = 0
    for lo, hi in segments(rows):
        group = rows[lo:hi]
        n = hi - lo
        longest = max(longest, n)
        c.update(
            runs=1,
            singletons=int(n == 1),
            pairs=int(n == 2),
            triples=int(n == 3),
            four_plus=int(n >= 4),
            eligible=n,
            tools=sum(x.tools for x in group),
            multiple=sum(x.tools > 1 for x in group),
            after_first=n - 1,
            later_ms=sum(x.duration for x in group[1:]),
            later_generated=sum(x.generated for x in group[1:]),
            first_generated=group[0].generated,
            first_ms=group[0].duration,
        )
        for length in (2, 3, 4, 8):
            c["limit" + str(length)] += n - (n + length - 1) // length
        if byte:
            for cap in (8192, 32768, 131072):
                starts = pack([x.size for x in group], cap)
                c["cap" + str(cap)] += n - len(starts)
    assert c["eligible"] == c["after_first"] + c["runs"]
    c.update(
        any_gain=int(c["after_first"] > 0),
        at10=int(bool(rows) and 10 * c["after_first"] >= len(rows)),
        at30=int(bool(rows) and 10 * c["after_first"] >= 3 * len(rows)),
    )
    return c, longest


def sight(required, groups):
    """First 1-based checkpoint covering a nonempty finite set, zero if never."""
    pending = set(required)
    if not pending:
        raise ValueError("empty target")
    for k, seen in enumerate(groups, 1):
        pending.difference_update(seen)
        if not pending:
            return k
    return 0


def suffix(required, groups):
    k = sight(required, groups)
    return len(groups) - k if k else 0
