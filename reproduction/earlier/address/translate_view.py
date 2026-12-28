"""Translate a selected label bound to one legacy OpenHands 1.73.1 display.

The host supplies the immutable text range that the old formatter used.
No file access. Do not feed these methods file coordinates from other sources.
"""

from dataclasses import dataclass
from sys import maxsize

from codec import _LIMIT, _NOTICE


@dataclass(frozen=True)
class BoundView:
    path: str
    revision: str
    request: str
    first: int
    last: int
    join: int | None
    omitted: int

    def resolve(self, label: int, *, path: str, revision: str, request: str) -> int:
        """Accept a displayed integer only for the original trusted view."""
        if (path, revision, request) != (self.path, self.revision, self.request):
            raise ValueError("View binding changed")
        if type(label) is not int or not self.first <= label <= self.last:
            raise ValueError("Missing or out-of-view label")
        if self.join is None or label < self.join:
            return label
        if label == self.join:
            raise ValueError("A row of joined fragments has no source address")
        return label + self.omitted


def bind(
    view: str,
    *,
    snippet: str,
    path: str,
    revision: str,
    request: str,
    start_line: int = 1,
) -> BoundView:
    """Require the exact, unmodified legacy numbered text and the full source range.

    Use trusted path, revision and request IDs from outside the model reply.
    The snippet includes the omitted text. It has normalized LF line endings.
    """
    if any(type(x) is not str or not x or "\0" in x for x in (path, revision, request)):
        raise ValueError("Missing identity")
    if type(snippet) is not str or "\r" in snippet or type(view) is not str:
        raise ValueError("Expected normalized text")
    if type(start_line) is not int or not 1 <= start_line <= maxsize:
        raise ValueError("Invalid starting line")
    join = None
    omitted = 0
    clipped = snippet
    if len(snippet) > _LIMIT:
        budget = _LIMIT - len(_NOTICE)
        left = (budget + 1) // 2
        right = len(snippet) - budget // 2
        join = start_line + snippet.count("\n", 0, left)
        omitted = snippet.count("\n", left, right)
        clipped = snippet[:left] + _NOTICE + snippet[right:]
    rows = clipped.split("\n")
    if rows[-1] == "":
        rows.pop()
    last = start_line + len(rows) - 1
    if last + omitted > maxsize:
        raise ValueError("Invalid final address")
    expected = f"Here's the result of running `cat -n` on {path}:\n"
    expected += "".join(f"{i:6}\t{row}\n" for i, row in enumerate(rows, start_line))
    if view != expected:
        raise ValueError("The supplied text does not match this legacy render")
    return BoundView(path, revision, request, start_line, last, join, omitted)
