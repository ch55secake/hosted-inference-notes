"""Convert placed, signed hunks to replacement intervals, using visible insertion anchors."""

from placement import Edit, apply, need


def changes(source, hunks):
    """Take (zero-based position, sequence of (sign, text)) pairs in original-file order."""
    stop = 0
    for start, hunk in hunks:
        need(type(start) is int and stop <= start <= len(source) and hunk)
        i = start
        block = None
        new = []
        for sign, text in hunk:
            need(sign in (" ", "-", "+") and type(text) is str)
            if sign != "+":
                need(i < len(source) and text == source[i])
            if sign == " ":
                if block is not None:
                    yield block, i, tuple(new)
                    block, new = None, []
            else:
                if block is None:
                    block = i
                if sign == "+":
                    new.append(text)
            i += int(sign != "+")
        if block is not None:
            yield block, i, tuple(new)
        stop = i


def anchored(source, runs, available):
    """Use the preceding row when both neighbors of an insertion are available."""
    groups = []
    stop = 0
    for i, j, new in runs:
        need(stop <= i <= j <= len(source))
        stop = j
        left, right = i, j
        if i == j:
            if i and i - 1 in available:
                left -= 1
            else:
                need(j < len(source) and j in available)
                right += 1
        need(all(k in available for k in range(left, right)))
        parts = []
        if groups and left < groups[-1][1]:
            prev_left, prev_right, parts = groups.pop()
            left, right = min(left, prev_left), max(right, prev_right)
        parts.append((i, j, new))
        groups.append((left, right, parts))

    result = []
    for left, right, parts in groups:
        pos = left
        text = []
        for i, j, new in parts:
            text.extend(source[pos:i])
            text.extend(new)
            pos = j
        text.extend(source[pos:right])
        result.append(Edit(left, right, tuple(text)))
    need(bool(result))
    apply(source, result)
    return tuple(result)
