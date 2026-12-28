"""One private review at a time. No filesystem, database or provider dependency.

Feed monotonic milliseconds from one session in order. The host must send every
invalidation, keep the prepared result private, discard stale asynchronous work
and recheck the current authoritative version before showing the result.
"""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class Action:
    kind: str
    epoch: int


class Review:
    def __init__(self, delay_ms=250):
        if type(delay_ms) is not int or delay_ms < 0:
            raise ValueError("delay")
        self.delay = delay_ms
        self.epoch = 0
        self.rev = None
        self.sent = False
        self.time = None
        self.key = None
        self.since = None

    def invalidate(self):
        action = Action("discard", self.epoch) if self.sent else None
        self.sent = False
        self.epoch += 1
        self.rev = None
        self.key = self.since = None
        return action

    def patched(self, revision):
        dropped = self.invalidate()
        if revision:
            self.rev = revision
        return dropped

    def before_tool(self):
        self.key = self.since = None

    def poll(self, revision, now_ms, row=None, *, empty=False, phase=None):
        """The row is the current eligible text part, before any tool in its decision."""
        if (
            not self.rev
            or revision != self.rev
            or type(now_ms) not in (int, float)
            or not isfinite(now_ms)
            or self.time is not None
            and now_ms < self.time
        ):
            return self.invalidate()
        self.time = now_ms
        if row is None or self.sent:
            self.before_tool()
            return None
        if empty:
            if row != self.key:
                self.since = now_ms
                self.key = row
            if now_ms - self.since < self.delay:
                return None
        else:
            self.before_tool()
            if phase != "final_answer":
                return None
        self.sent = True
        return Action("prepare", self.epoch)

    def finish(self, revision, *, clean, reported):
        """Only the host supplies a clean final report and a fresh version check."""
        if not clean or not self.rev or revision != self.rev:
            return self.invalidate()
        self.before_tool()
        if not reported:
            return None
        action = Action("ready", self.epoch) if self.sent else None
        self.invalidate()
        return action
