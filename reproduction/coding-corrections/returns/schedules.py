"""Frozen display controls and timing schedules for one CLI run at a time."""

from itertools import product


def schedules():
    base = [
        (action, code) for action, code in product(("report", "edit", "read"), (0, 1))
    ] + [("plain", 0)]
    for block, delay in enumerate((50, 350, 1250)):
        jobs = [(streamed, a, code) for a, code in base for streamed in (False, True)]
        if block == 1:
            jobs.reverse()
        if block == 2:
            jobs = jobs[5:] + jobs[:5]
        for streamed, a, code in jobs:
            yield block, streamed, a, code, delay


def managed():
    for b, hold in enumerate((50, 350, 1250)):
        yield from (x for x in schedules() if x[0] == b)
        for action in ("memo", "late"):
            for code in (0, 1):
                for streamed in (False, True):
                    yield b, streamed, action, code, hold


def hosts():
    arms = ("early", "pending", "foreground", "native")
    keys = [
        (arm, code, delay)
        for delay in (150, 650, 2000)
        for code in (0, 1)
        for arm in arms
    ]
    for b, order in enumerate((keys, list(reversed(keys)))):
        for mode, code, hold in order:
            yield b, mode, code, hold


def long_plan():
    for i, b in enumerate((1, 0)):
        for mode in ("default", "wide") if not i else ("wide", "default"):
            yield mode, b, 124000, bool(i), "caelum"


def short_plan():
    arms = (
        ("serial", "caelum"),
        ("default", "caelum"),
        ("wide", "caelum"),
        ("short", "caelum"),
        ("async", "caelum"),
        ("short", "native"),
    )
    cases = [
        (m, code, 1200, reverse, c)
        for code in (1, 0)
        for reverse in (False, True)
        for m, c in arms
    ]
    yield from cases
    yield from reversed(cases)
