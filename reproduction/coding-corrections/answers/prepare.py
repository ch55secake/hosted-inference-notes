"""A revision-bound preview and a replay of recorded clocks.

The caller is responsible for deriving an authoritative version and for cancelling
every outstanding computation on revision change. This module returns only cues.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lead import first, quantiles, read, stream

GAPS = (250, 500, 1000, 2000)
RULES = ("edit", "token", "blank", "after_comment", "phase") + tuple(
    k + str(t) for t in GAPS for k in ("wait", "hybrid")
)


@dataclass(frozen=True)
class Signal:
    born: int
    last: int
    phase: str | None


def cues(event):
    for p in event["parts"]:
        if p.get("type") == "tool":
            return
        if p.get("type") != "text":
            continue
        t, u = p.get("stored") or (None, None)
        if type(t) is int and type(u) is int and 0 < t <= u:
            yield Signal(t, u, first([p]))


class Book:
    def __init__(self):
        self.counts = {k: Counter() for k in RULES}
        self.leads = defaultdict(list)
        self.scope = Counter()
        self.reset()

    def reset(self):
        self.rev = None
        self.marks = {}
        self.comment = False
        self.eligible = None

    def mark(self, k, t):
        if self.rev and t is not None and t >= self.eligible:
            self.marks[k] = min(t, self.marks.get(k, t))

    def text(self, p):
        self.mark("blank", p.born)
        if self.comment:
            self.mark("after_comment", p.born)
        for ms in GAPS:
            if p.born + ms < p.last:
                self.mark("wait" + str(ms), p.born + ms)
                self.mark("hybrid" + str(ms), p.born + ms)
            if p.phase == "final_answer":
                self.mark("hybrid" + str(ms), p.last)
        if p.phase == "final_answer":
            self.mark("phase", p.last)
        if p.phase == "commentary":
            self.comment = True

    def close(self, at=None):
        if self.rev:
            self.scope.update(versions=1, reports=at is not None)
            for k, t in self.marks.items():
                useful = at is not None and t <= at
                self.counts[k].update(issued=1, useful=useful, discarded=not useful)
                if useful:
                    self.leads[k].append(at - t)
        self.reset()

    def ingest(self, event):
        if event["kind"] != "assistant":
            self.close()
            return
        x = read(event)
        v = x.q.event
        if self.rev and v.start != self.rev:
            self.close()
        if self.rev:
            if x.ticks:
                self.mark("token", x.ticks[1])
            for p in cues(event):
                self.text(p)
        if not v.ok or not v.end or v.changed or v.patch:
            self.close()
            if v.ok and v.patch and v.changed and x.ticks:
                self.rev = v.end
                self.eligible = x.ticks[-1]
                self.mark("edit", self.eligible)
        elif v.stop:
            self.close(x.ticks[-1] if x.ticks else None)

    def outcome(self):
        self.close()
        policies = {}
        for k in RULES:
            c = self.counts[k]
            q = self.leads[k]
            assert (
                len(q) == c["useful"] <= self.scope["reports"]
                and c["issued"] <= self.scope["versions"]
            )
            z = quantiles(q)
            for la in (25, 100, 250):
                for setup in (100, 250, 500, 1000):
                    z[f"lag_{la}_{setup}"] = sum(min(setup, max(0, t - la)) for t in q)
            policies[k] = dict(counts=c, lead=z)
        return dict(scope=self.scope, policies=policies)


def aggregate(sessions):
    b = Book()
    for events in sessions:
        for q in events:
            b.ingest(q)
        b.close()
    return b.outcome()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("inputs", nargs="+", type=Path)
    a = p.parse_args()
    try:
        obj = aggregate(stream(path) for path in a.inputs)
    except Exception:
        raise SystemExit("Check timestamped local events.") from None
    print(json.dumps(obj, sort_keys=True, indent=1))
