"""Pick a completion marker for one standalone OpenCode JSON invocation.

Stream each line to its original destination unchanged. Also pass each parsed
event to Boundary.feed, in order. Record the last visible text by message.
After draining stdout and reaping the process, call close with its exit code.
Its optional Answer identifies the last stopped step. A None result leaves the
invocation unclassified. It says nothing about the status of a background job.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Answer:
    session: str
    message: str
    line: int


class Boundary:
    def __init__(self):
        self.session = None
        self.open_message = None
        self.mark = None
        self.count = 0
        self.broken = False
        self.closed = False
        self.previous = set()
        self.waiting = False

    def invalidate(self):
        self.broken = True
        self.mark = None

    def feed(self, event):
        if self.closed:
            raise RuntimeError("stream closed")
        self.count += 1
        if self.broken:
            return
        if not isinstance(event, dict):
            self.invalidate()
            return
        ty = event.get("type")
        part = event.get("part")
        sid = event.get("sessionID")
        if ty == "background_wait":
            if (
                self.session is None
                or sid != self.session
                or self.open_message is not None
                or (self.mark is None and not self.waiting)
                or not isinstance(event.get("jobs"), list)
                or not event["jobs"]
            ):
                self.invalidate()
            else:
                self.mark = None
                self.waiting = True
            return
        if not isinstance(part, dict) or not isinstance(sid, str) or not sid:
            self.invalidate()
            return
        msg = part.get("messageID")
        if self.session is None:
            self.session = sid
        if (
            sid != self.session
            or part.get("sessionID") != sid
            or not isinstance(msg, str)
            or not msg
        ):
            self.invalidate()
            return
        if (
            ty == "step_start"
            and self.open_message is None
            and msg not in self.previous
        ):
            self.mark = None
            self.waiting = False
            self.previous.add(msg)
            self.open_message = msg
            return
        if self.open_message != msg:
            self.invalidate()
            return
        if ty in ("tool_use", "text", "reasoning"):
            return
        if ty == "step_finish" and part.get("reason") in ("tool-calls", "stop"):
            self.open_message = None
            if part["reason"] == "stop":
                self.mark = Answer(sid, msg, self.count)
            return
        self.invalidate()

    def close(self, exit_code, *, drained):
        if self.closed:
            raise RuntimeError("stream closed")
        self.closed = True
        if (
            self.broken
            or self.open_message is not None
            or drained is not True
            or type(exit_code) is not int
            or exit_code != 0
        ):
            return None
        return self.mark
