"""Exploratory compact-format and line-alignment controls for paper 26."""

import re
from bisect import bisect_right
from difflib import SequenceMatcher
from itertools import permutations
from unicodedata import normalize

from codec import HEADER, TAIL, common, require

ORDERS = tuple(permutations(("command", "new_str", "old_str", "path")))
MODES = ("literal", "splice", "lines", "words")
STORAGE = ("inline", "range")
FORMATS = tuple(f"{store}_{mode}" for store in STORAGE for mode in MODES)


def supported(prose, args):
    return (
        tuple(args) in ORDERS
        and args["command"] == "str_replace"
        and all(
            t == normalize("NFC", t) and "<|" not in t
            for t in (prose or "", args["old_str"], args["new_str"], args["path"])
        )
    )


def pieces(value, kind):
    if kind == "lines":
        return value.splitlines(keepends=True)
    return re.findall(r"\w+|\s+|[^\w\s]", value)


def copy_plan(old, new, kind):
    """A copy starts at an absolute old byte offset and has a byte length.

    Avoid paying for a separate copy instruction for a short word. Encode
    unmatched spans as length-prefixed literals. The 16-byte cutoff was chosen
    as a heuristic for this diagnostic, not as a token optimum.
    """
    source = pieces(old, kind)
    target = pieces(new, kind)
    require("".join(source) == old and "".join(target) == new)
    offsets = [0]
    for part in source:
        offsets.append(offsets[-1] + len(part.encode()))
    out = []
    low = 0
    for a, b, n in SequenceMatcher(
        None, source, target, autojunk=(kind == "words")
    ).get_matching_blocks():
        width = offsets[a + n] - offsets[a]
        if width < 16:
            continue
        if b > low:
            chunk = "".join(target[low:b])
            out.extend((f"+{len(chunk.encode())}\n", chunk))
        out.append(f"={offsets[a]} {width}\n")
        low = b + n
    if low < len(target):
        chunk = "".join(target[low:])
        out.extend((f"+{len(chunk.encode())}\n", chunk))
    return "".join(out)


def recover_copy(old, body):
    data = old.encode()
    out = []
    lower = 0
    while body:
        op, sep, body = body.partition(b"\n")
        require(sep and op[:1] in (b"+", b"="))
        if op.startswith(b"+"):
            n = int(op[1:])
            require(0 < n <= len(body))
            out.append(body[:n].decode())
            body = body[n:]
        else:
            start, n = map(int, op[1:].split(b" "))
            require(lower <= start and 0 < n <= len(data) - start)
            out.append(data[start : start + n].decode())
            lower = start + n
    return "".join(out)


def build(snapshot, prose, args):
    """Represent the same four ordered fields with a fixed positional grammar."""
    require(supported(prose, args))
    order = chr(65 + ORDERS.index(tuple(args)))
    plen = -1 if prose is None else len(prose.encode())
    path = args["path"]
    old = args["old_str"]
    new = args["new_str"]
    left = common(old, new)
    right = common(old[left:][::-1], new[left:][::-1])
    p, q = len(old[:left].encode()), len(old[len(old) - right :].encode())
    parts = {
        "literal": ("", new),
        "splice": (f" {p} {q}", new[left : len(new) - right]),
        "lines": ("", copy_plan(old, new, "lines")),
        "words": ("", copy_plan(old, new, "words")),
    }
    formats = {}
    for store in STORAGE:
        if store == "range":
            start, end = snapshot.interval(old)
            number = f"{start} {end}"
            first = snapshot.key
        else:
            number = str(len(old.encode()))
            first = old
        for mode, (fields, last) in parts.items():
            mark = "rc" if store == "range" else "ic"
            code = {"literal": "l", "splice": "s", "lines": "d", "words": "d"}[mode]
            heading = (
                f"{mark}{code}{order} {plen} {len(path.encode())} {number}{fields}\n"
            )
            records = "\n".join([prose or "", path, first, last])
            formats[f"{store}_{mode}"] = HEADER + heading + records + TAIL
    require(tuple(formats) == FORMATS)
    return formats


def consume(data, n):
    require(0 <= n < len(data) and data[n] == 10)
    return data[:n].decode(), data[n + 1 :]


def decode(record, snapshot=None):
    require(record.startswith(HEADER) and record.endswith(TAIL))
    head, sep, rest = record[len(HEADER) : -len(TAIL)].partition("\n")
    marker, *data = head.split(" ")
    require(sep and len(marker) == 4 and marker[:2] in ("ic", "rc"))
    mode = marker[2]
    index = ord(marker[-1]) - 65
    require(mode in "lsd" and 0 <= index < len(ORDERS))
    plen, path_len, *other = map(int, data)
    require(plen >= -1)
    prose, body = consume(rest.encode(), max(plen, 0))
    path, body = consume(body, path_len)
    if marker.startswith("ic"):
        n, *other = other
        old, body = consume(body, n)
    else:
        start, end, *other = other
        digest, body = consume(body, 43)
        require(
            snapshot is not None and snapshot.path == path and snapshot.key == digest
        )
        old = snapshot.resolve(start, end)
    if mode == "s":
        p, q = other
        encoded = old.encode()
        require(p >= 0 and q >= 0 and p + q <= len(encoded))
        new = (
            encoded[:p].decode() + body.decode() + encoded[len(encoded) - q :].decode()
        )
    else:
        require(not other)
        new = recover_copy(old, body) if mode == "d" else body.decode()
    values = {"path": path, "command": "str_replace", "old_str": old, "new_str": new}
    return (None if plen < 0 else prose), {k: values[k] for k in ORDERS[index]}


def aligned(text, start, end):
    return (
        0 <= start < end <= len(text)
        and (start == 0 or text[start - 1] == "\n")
        and (end == len(text) or text[end] == "\n" or text[end - 1] == "\n")
    )


def line_trim(text, position, old, new):
    """Maximize total common context removed with a line-aligned search.

    The normalized unshortened call remains the fallback. Keep the start just
    after LF or at file start. Keep the end just before or after LF or at EOF.
    For each feasible left, binary-search the sorted possible right lengths.
    """
    p = common(old, new)
    q = common(old[::-1], new[::-1])
    lefts = [
        a for a in range(p + 1) if position + a == 0 or text[position + a - 1] == "\n"
    ]
    rights = []
    for b in range(min(len(old) - 1, q) + 1):
        end = position + len(old) - b
        if end == len(text) or text[end] == "\n" or text[end - 1] == "\n":
            rights.append(b)
    best = (0, 0, 0)
    for a in lefts:
        limit = min(len(old) - a - 1, len(new) - a)
        lo, hi = -1, bisect_right(rights, limit)
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            b = rights[mid]
            part = old[a : len(old) - b]
            if text.find(part) == text.rfind(part) == position + a:
                lo = mid
            else:
                hi = mid
        if lo >= 0:
            b = rights[lo]
            best = max(best, (a + b, a, b))
    return best[1:]
