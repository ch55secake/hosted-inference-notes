"""Describe starts relative to power transitions. No delay or change is applied."""

import argparse
import json
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clock import decisions, input_groups
from power import Calendar, periods


class Sequence:
    def __init__(self, ticks):
        self.short = Calendar(ticks)
        self.extended = Calendar(ticks, True)
        self.ticks = ticks
        self.at = [t for t, k in ticks]
        self.wakes = [t for t, k in ticks if k == "Wake"]
        self.sleeps = [t for t, k in ticks if k == "Sleep"]

    def last(self, t):
        return bisect_right(self.at, t) - 1

    def state(self, t, margin=0):
        if type(t) is not int or not self.at[0] <= t < self.at[-1]:
            return "unknown"
        k = self.last(t)
        if min(t - self.at[k], self.at[k + 1] - t) < margin:
            return "edge"
        return self.ticks[k][1]

    def previous(self, t):
        if type(t) is not int or not self.at[0] <= t < self.at[-1]:
            return "unknown"
        k = self.last(t)
        return self.ticks[k - 1][1] if k else "unknown"

    def wake_delay(self, t):
        j = bisect_right(self.wakes, t)
        return (
            self.wakes[j] - t if 0 <= (t - self.at[0]) and j < len(self.wakes) else None
        )


def summarize(sessions, ticks, margin=0):
    book = Sequence(ticks)
    table = defaultdict(Counter)
    members = defaultdict(set)
    projects = defaultdict(set)
    for j, (g, rows) in enumerate(sessions):
        prev = None
        depth = 0
        for x in rows:
            if not x.valid:
                table["unavailable"].update(n=1, transport=x.status == "transport")
                depth = 0
                prev = None
                continue
            adjacent = prev is not None and prev.follows == x.status and x.t >= prev.e
            if not adjacent:
                depth = 0
            now = book.state(x.t, margin)
            first = book.state(x.f, margin)
            end = book.state(x.s, margin)
            dark = now == "DarkWake" and book.previous(x.t) == "Sleep"
            failed = x.status == "transport"
            result = x.status == "normal"
            clean = depth > 0
            alarms = x.alarm("first", 300000) is not None
            gap = book.wake_delay(x.t)
            duration = x.e - x.t
            flags = {
                "all": True,
                "start_" + now: True,
                "first_" + first: True,
                "end_" + end: True,
                "alarm": alarms,
                "after_failure": clean,
                "after_two": depth >= 2,
                "dark": dark,
                "dark_first": dark and not clean,
                "dark_retry": dark and clean,
                "dark_two": dark and depth >= 2,
                "dark_one": dark and depth == 1,
                "dark_later": dark and depth > 2,
                "dark_after_normal": dark and adjacent and prev.status == "normal",
                "cross_sleep": bool(book.short.lost(x.f, x.s)),
                "overlap": book.extended.lost(x.t, x.e) > 0,
            }
            for rule, on in flags.items():
                if not on:
                    continue
                members[rule].add(j)
                projects[rule].add(g)
                table[rule].update(
                    n=1,
                    normal=result,
                    transport=failed,
                    timed_out=x.timed_out,
                    aborted=x.status == "aborted",
                    alarm=alarms,
                    gen=x.output,
                    tools=int(bool(x.ran)),
                    following=x.follows != "break",
                    following_normal=x.follows == "normal",
                    ms=duration,
                    covered=now != "unknown",
                    sleep_ms=book.short.lost(x.t, x.e),
                    transport_ms=duration if failed else 0,
                    held_normal_ms=gap if result and gap is not None else 0,
                    held_beyond_stop=result and gap is not None and gap > duration,
                    has_wake=gap is not None,
                    through_next_sleep=book.short.lost(x.f, x.s) > 0,
                    valid_dark=dark,
                    prior=clean,
                )
            depth = depth + 1 if failed and not x.ran and x.can_dispatch else 0
            prev = x
    for k in members:
        table[k].update(sessions=len(members[k]), projects=len(projects[k]))
    return dict(table)


def project(table):
    """Publish counts for the deferral comparison without individual clock data."""
    keep = (
        "n",
        "transport",
        "normal",
        "alarm",
        "held_beyond_stop",
        "sessions",
        "projects",
    )
    return {
        key: {k: q[k] for k in (keep if key != "all" else ("n", "alarm"))}
        for key, q in table.items()
        if key in {"all", "dark", "dark_retry", "dark_two"}
    }


def analyse(sessions, ticks):
    return {str(ms): project(summarize(sessions, ticks, ms)) for ms in (0, 1000, 2000)}


def durations(ticks, values):
    counts = Counter()
    ref = dict(periods(ticks, False))
    for t, n in values:
        counts["recorded"] += 1
        if t not in ref:
            continue
        delta = abs(ref[t] - t - n)
        counts.update(
            n=1, match=delta == 0, within=delta <= 2000, mismatch=delta > 2000
        )
    return counts


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("transitions", type=Path)
    arg.add_argument("inputs", nargs="+")
    p = arg.parse_args()
    try:
        ticks = json.loads(p.transitions.read_bytes())
        out = analyse(
            [(g, list(decisions(s))) for g, s in input_groups(p.inputs)], ticks
        )
    except Exception:
        raise SystemExit("Invalid projection or power observations.") from None
    print(json.dumps(out, sort_keys=True, indent=1))
