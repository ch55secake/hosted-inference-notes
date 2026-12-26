"""Reversible padding for trusted, corrected OpenHands numbered file views only.

Pass the exact path and first line from the editor request. A malformed or
ambiguous display raises ValueError. Never apply this to arbitrary model text.
"""

from sys import maxsize

# Pinned OpenHands text view format. See OpenHands-LICENSE.
_LIMIT = 16_000
_NOTICE = (
    "<response clipped><NOTE>Due to the max output limit, only part of this file "
    "has been shown to you. You should retry this tool after you have searched "
    "inside the file with `grep -n` in order to find the line numbers of what "
    "you are looking for.</NOTE>"
)
_HEAD = (_LIMIT - len(_NOTICE) + 1) // 2
_DIGITS = len(str(maxsize))


def compact(
    view: str, *, path: str, start_line: int = 1, clipped: bool | None = None
) -> str:
    """Remove only ASCII padding before printed line numbers and the join mark."""
    return _rewrite(view, path, start_line, clipped, restore=False)


def expand(
    view: str, *, path: str, start_line: int = 1, clipped: bool | None = None
) -> str:
    """Restore the exact six-column minimum width of a compact display."""
    return _rewrite(view, path, start_line, clipped, restore=True)


def _rewrite(
    view: str, path: str, start_line: int, clipped: bool | None, *, restore: bool
) -> str:
    if not isinstance(path, str) or not path or "\0" in path:
        raise ValueError("expected the editor's exact path")
    if type(start_line) is not int or not 1 <= start_line <= maxsize:
        raise ValueError("invalid first line")
    if clipped is not None and type(clipped) is not bool:
        raise ValueError("expected a boolean clipping flag or None")
    header = f"Here's the result of running `cat -n` on {path}:\n"
    if (
        not isinstance(view, str)
        or not view.startswith(header)
        or not view.endswith("\n")
    ):
        raise ValueError("expected a complete numbered editor view")
    if len(view) - len(header) > (_LIMIT + 1) * (_DIGITS + 2):
        raise ValueError("oversized editor view")

    # A literal notice in file content never supplies a line label.
    rows = view[len(header) :].split("\n")
    offset = 0
    expected = start_line
    seen_join = after_join = notice_at_cut = False
    for i, row in enumerate(rows[:-1]):
        field, tab, text = row.partition("\t")
        token = field.lstrip(" ")
        padded = token.rjust(6)
        if not tab or field != (token if restore else padded):
            raise ValueError("invalid line field or delimiter")
        at_cut = offset <= _HEAD and text.startswith(_NOTICE, _HEAD - offset)
        notice_at_cut |= at_cut
        if token == "...":
            if seen_join or not at_cut:
                raise ValueError("unexpected join marker")
            seen_join = after_join = True
            expected += 1
        else:
            if (
                not 1 <= len(token) <= _DIGITS
                or not token.isascii()
                or not token.isdecimal()
                or token[0] == "0"
            ):
                raise ValueError("invalid decimal label")
            number = int(token)
            if not expected <= number <= maxsize or (
                number != expected and not after_join
            ):
                raise ValueError("invalid line sequence")
            expected = number + 1
            after_join = False
        rows[i] = (padded if restore else token) + tab + text
        # The renderer adds one LF if the source did not end with one.
        offset += len(text) + 1
        if offset > _LIMIT + 1 or (offset == _LIMIT + 1 and not text):
            raise ValueError("oversized source display")

    if seen_join and offset < _LIMIT:
        raise ValueError("short clipped display")
    if clipped is not None and clipped != seen_join:
        raise ValueError("clipping state disagrees with editor metadata")
    if clipped is None and not seen_join and notice_at_cut and offset >= _LIMIT:
        raise ValueError("ambiguous numbered join, supply trusted clipping state")
    return header + "\n".join(rows)
