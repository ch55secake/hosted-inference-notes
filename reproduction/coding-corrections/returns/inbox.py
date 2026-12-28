"""Small passive reducer for a single ordered stream and one known session.

The input must come from the authorised host event stream, never from a log,
a shell message or a language model. Drop the instance on disconnect, restart
or replay. A receipt describes observed order and provides no authority to act.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Delivery:
    inbox: str
    shell: str
    code: int
    later_edit: bool


def key(x):
    return isinstance(x, str) and bool(x)


def mapping(x):
    return x if isinstance(x, dict) else {}


class Order:
    def __init__(self, session):
        if not key(session):
            raise ValueError("session")
        self.session = session
        self.calls = {}
        self.shells = set()
        self.received = set()
        self.claimed = set()
        self.seen = set()
        self.queue = {}
        self.broken = False
        self.pos = 0
        self.last = 0

    def invalidate(self):
        self.broken = True
        self.queue.clear()
        self.calls.clear()
        self.shells.clear()

    def status(self, shell):
        """Describe only an explicit host-selected job, without inferring task completion."""
        if self.broken or not key(shell) or shell not in self.shells:
            return "unknown"
        if shell in self.received:
            return "delivered"
        if shell in self.claimed:
            return "queued"
        return "launched"

    def feed(self, kind, data):
        if self.broken:
            return
        d = mapping(data)
        if kind == "server.disconnected":
            self.invalidate()
            return
        if d.get("sessionID") != self.session:
            return
        self.pos += 1
        if kind in (
            "session.tool.input.started",
            "session.tool.called",
            "session.tool.success",
            "session.tool.failed",
        ):
            call = (d.get("assistantMessageID"), d.get("id"))
            if not all(map(key, call)):
                self.invalidate()
                return
            if kind == "session.tool.input.started":
                if call in self.calls:
                    self.invalidate()
                    return
                self.calls[call] = (d.get("name"), 0)
                return
            if call not in self.calls:
                return
            name, at = self.calls[call]
            if kind == "session.tool.called":
                if at != 0:
                    self.invalidate()
                    return
                self.calls[call] = (name, self.pos)
                return
            self.calls[call] = (name, -1)
            if kind != "session.tool.success" or at <= 0:
                return
            meta = mapping(d.get("metadata"))
            if (
                name in ("edit", "patch")
                and isinstance(meta.get("files"), list)
                and meta["files"]
            ):
                self.last = max(self.last, at)
            if name == "shell" and meta.get("status") == "running":
                shell = meta.get("shellID")
                if not key(shell) or shell in self.shells:
                    self.invalidate()
                    return
                self.shells.add(shell)
            return
        if kind not in ("session.inbox.enqueued", "session.inbox.delivered"):
            return
        inbox = d.get("inboxID")
        if not key(inbox):
            self.invalidate()
            return
        if kind == "session.inbox.enqueued":
            if inbox in self.seen:
                self.invalidate()
                return
            self.seen.add(inbox)
            item = mapping(d.get("item"))
            if item.get("type") != "synthetic":
                return
            m = mapping(mapping(item.get("payload")).get("metadata"))
            if m.get("source") != "shell" or m.get("state") != "completed":
                return
            shell = m.get("shellID")
            code = m.get("exit")
            if not key(shell) or type(code) is not int or shell not in self.shells:
                return
            if shell in self.claimed:
                self.invalidate()
                return
            self.claimed.add(shell)
            self.queue[inbox] = (self.pos, shell, code)
            return
        item = self.queue.pop(inbox, None)
        if item is None:
            return
        at, shell, code = item
        self.received.add(shell)
        return Delivery(inbox, shell, code, self.last > at)
