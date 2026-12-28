"""Passive UI hint for one already decoded Responses stream.

Use one object per response. The host remains responsible for real completion.
The observer reads no files, sends nothing and retains no message text.
"""

FINAL = "final_answer"
COMMENT = "commentary"


class Hint:
    def __init__(self):
        self.active = False
        self.blocked = False
        self.completed = False
        self.closed = False
        self.expected = None
        self.current = None
        self.seen = False
        self.phase = None
        self.answer = None
        self.number = 0
        self.response = None

    def cancel(self):
        visible = self.active
        self.active = False
        self.blocked = True
        return "withdraw" if visible else None

    def show(self):
        if self.active or not self.seen or self.phase != FINAL:
            return
        self.answer = self.current
        self.active = True
        return "preview"

    def feed(self, event):
        if self.closed or self.blocked:
            return
        if not isinstance(event, dict) or self.completed:
            return self.cancel()
        seq = event.get("sequence_number")
        if (
            type(seq) is not int
            or seq < 0
            or (self.expected is not None and seq != self.expected)
        ):
            return self.cancel()
        self.expected = seq + 1
        name = event.get("type")
        if not isinstance(name, str):
            return self.cancel()
        if name == "response.created":
            if self.response is not None:
                return self.cancel()
            payload = event.get("response")
            if not isinstance(payload, dict):
                return self.cancel()
            ident = payload.get("id")
            if not isinstance(ident, str) or not 1 <= len(ident) <= 256:
                return self.cancel()
            self.response = ident
            return
        if self.response is None:
            return self.cancel()
        if name == "response.in_progress":
            return
        if name in ("response.output_item.added", "response.output_item.done"):
            item = event.get("item")
            idx = event.get("output_index")
            if not isinstance(item, dict) or type(idx) is not int or idx != self.number:
                return self.cancel()
            i = item.get("id")
            if not isinstance(i, str) or not 1 <= len(i) <= 256:
                return self.cancel()
            kind = item.get("type")
            if kind not in ("message", "reasoning"):
                return self.cancel()
            if kind == "message" and item.get("role") != "assistant":
                return self.cancel()
            p = item.get("phase")
            if p not in (None, FINAL, COMMENT):
                return self.cancel()
            key = (idx, i, kind)
            if name.endswith(".added"):
                if self.current or self.active:
                    return self.cancel()
                self.current = key
                self.phase = p
                self.seen = False
                return
            if self.current != key:
                return self.cancel()
            if p is not None:
                self.phase = p
            if self.active and self.phase != FINAL:
                return self.cancel()
            action = self.show()
            self.current = None
            self.number += 1
            return action
        if name == "response.completed":
            r = event.get("response")
            if (
                not isinstance(r, dict)
                or r.get("id") != self.response
                or r.get("status") != "completed"
                or r.get("error")
                or self.current
            ):
                return self.cancel()
            items = r.get("output")
            if not isinstance(items, list) or len(items) != self.number:
                return self.cancel()
            if self.active:
                n, i, _ = self.answer
                final = items[n]
                if (
                    not isinstance(final, dict)
                    or final.get("id") != i
                    or final.get("type") != "message"
                    or final.get("role") != "assistant"
                    or final.get("status") != "completed"
                    or final.get("phase") not in (FINAL, None)
                ):
                    return self.cancel()
            self.completed = True
            return
        if name in (
            "response.content_part.added",
            "response.content_part.done",
            "response.output_text.delta",
            "response.output_text.done",
        ):
            if self.current != (
                event.get("output_index"),
                event.get("item_id"),
                "message",
            ):
                return self.cancel()
            if name == "response.output_text.delta":
                delta = event.get("delta")
                if not isinstance(delta, str):
                    return self.cancel()
                self.seen |= bool(delta.strip())
                return self.show()
            return
        if (
            name.startswith("response.reasoning_")
            and self.current
            and self.current[-1] == "reasoning"
        ):
            return
        return self.cancel()

    def close(self, clean_stop=False):
        """Call on normal host stop, error, cancellation or end of input."""
        if self.closed:
            return
        self.closed = True
        if self.active and self.completed and clean_stop is True:
            self.active = False
            return "confirmed"
        return self.cancel()
