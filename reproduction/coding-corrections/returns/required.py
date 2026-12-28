"""Track only host-selected required shells on one continuous session.

The host must bind each slot to one authenticated shell call. Pass its
structured successful tool metadata to record(). Pass Delivery objects
from the same session's Order to deliver(). Discard both reducers together
on any ambiguity, reset or disconnection. No shell content is inspected.
"""

from __future__ import annotations


class Required:
    def __init__(self, slots):
        if isinstance(slots, (str, bytes)):
            raise ValueError("expected a collection of required calls")
        names = tuple(slots)
        if (
            not names
            or not all(type(k) is str and k for k in names)
            or len(set(names)) != len(names)
        ):
            raise ValueError("distinct nonempty call names required")
        self._names = names
        self._seen = set()
        self._pending = {}
        self._outcomes = {}
        self._broken = False

    def invalidate(self):
        self._broken = True
        self._pending.clear()
        self._outcomes.clear()

    def record(self, slot, metadata):
        if self._broken:
            return
        if slot not in self._names or slot in self._seen or type(metadata) is not dict:
            self.invalidate()
            return
        self._seen.add(slot)
        if metadata.get("status") == "running":
            job = metadata.get("shellID")
            if (
                type(job) is not str
                or not job
                or job in self._pending
                or metadata.get("exit") is not None
            ):
                self.invalidate()
                return
            self._pending[job] = slot
        elif type(metadata.get("exit")) is int and metadata.get("status") in (
            None,
            "completed",
        ):
            self._outcomes[slot] = metadata["exit"]
        else:
            self.invalidate()

    def deliver(self, receipt):
        if self._broken or receipt is None:
            return
        shell = receipt.shell
        if shell not in self._pending:
            return
        slot = self._pending[shell]
        if slot in self._outcomes or type(receipt.code) is not int:
            self.invalidate()
            return
        self._outcomes[slot] = receipt.code

    @property
    def state(self):
        if self._broken:
            return "unknown"
        if len(self._seen) < len(self._names):
            return "awaiting tools"
        return "observed" if len(self._outcomes) == len(self._names) else "waiting"

    def exits(self):
        """Return every exit together, including failures. No claim about the reply."""
        if self.state != "observed":
            return None
        return {k: self._outcomes[k] for k in self._names}
