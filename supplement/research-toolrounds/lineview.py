"""Read-only, text-only comparison of whole or ranged file displays.

The input is one authorized snapshot after universal-newline decoding.
The editor enforces the path policy, size limits and file type upstream.
No function here opens a file or executes an action.
"""

# Match the length of the text marker used by the 2026-12-25 OpenHands SDK.
# Supplied by the benchmark when reproducing the historical renderer.
NOTICE_LENGTH = 250
LIMIT = 16_000


def lines(text):
    """Follow Python text-file iteration on a string with normalized LF breaks."""
    rows = text.split("\n")
    if rows[-1] == "":
        rows.pop()
    return rows


def read_range(start, end, n):
    """Inclusive bounds for ordinary text reads. Invalid starts remain invalid."""
    if (
        type(start) is not int
        or type(end) is not int
        or not 1 <= start <= n
        or (end != -1 and end < start)
    ):
        raise ValueError("invalid view range")
    return start, n if end == -1 else min(n, end)


def show(
    text,
    start=1,
    limit=LIMIT,
    notice_len=NOTICE_LENGTH,
    compact=False,
    wire_notice=None,
):
    """Render truthful line addresses, with the same head and tail as the SDK.

    Return the numbered body. The existing one-line path header belongs
    to the caller. The seam has no number because its two fragments may
    come from different rows. Unclipped displays retain the usual gutter.
    Supply the original LF-free notice to reproduce the production patch.
    """
    if type(start) is not int or start < 1:
        raise ValueError("expected a one-based starting line")
    if len(text) <= limit:
        return "".join(f"{i:6}\t{row}\n" for i, row in enumerate(lines(text), start))
    if wire_notice is not None and (
        len(wire_notice) != notice_len or "\n" in wire_notice
    ):
        raise ValueError("unexpected notice format")
    if limit < notice_len + 2 or notice_len < 100:
        raise ValueError("insufficient room for a clipping notice and both fragments")
    head = (limit - notice_len + 1) // 2
    tail_at = len(text) - (limit - notice_len) // 2
    skipped = text.count("\n", head, tail_at)
    seam = start + text.count("\n", 0, head)
    notice = (
        wire_notice
        or f"<response clipped> [fragments only, {skipped} newlines omitted] "
    )
    pieces = text[:head] + notice + text[tail_at:]
    out = []
    for i, row in enumerate(lines(pieces), start):
        if i == seam:
            seam_label = "   ..." if wire_notice and not compact else "..."
            out.append(f"{seam_label}\t{row}\n")
        else:
            absolute = i + (skipped if i > seam else 0)
            gutter = str(absolute) if compact else f"{absolute:6}"
            out.append(f"{gutter}\t{row}\n")
    return "".join(out)


def bounded(text, start, max_chars, max_tokens, count, notice_len=NOTICE_LENGTH):
    """Return a compact display within both caps, plus the chosen source limit.

    count includes any fixed path header or message wrappers the caller
    needs to charge. max_chars is for the body, including its gutters.
    """
    limit = LIMIT
    while limit >= notice_len + 2:
        body = show(text, start, limit, notice_len, compact=True)
        if len(body) <= max_chars and count(body) <= max_tokens:
            return body, limit
        limit -= 128
    raise ValueError("no two-sided view fits these budgets")
