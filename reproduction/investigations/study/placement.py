"""Local, data-only patch rendering against a pinned LF text buffer.

No I/O or evaluation. The editor must protect the version check through application.
This intentionally models a leftmost exact matcher, not arbitrary tool behavior.
"""

from dataclasses import dataclass
from difflib import SequenceMatcher
from hashlib import sha256
import re


@dataclass(frozen=True)
class Edit:
    start: int
    stop: int
    replacement: tuple


@dataclass(frozen=True)
class Chunk:
    start: int
    stop: int
    header: str
    lines: tuple
    new: tuple


class Refused(ValueError):
    pass


def need(condition):
    if not condition:
        raise Refused("invalid or unavailable evidence")


def rows(body):
    need(type(body) is bytes and body.endswith(b"\n") and b"\r" not in body and b"\0" not in body)
    return tuple(body[:-1].decode("utf8").split("\n"))


def normalized(a, b, available):
    """Use either adjacent original row for a pure insertion. Coordinates are zero-based."""
    parts = []
    for kind, i, j, m, n in SequenceMatcher(None, a, b).get_opcodes():
        if kind == "equal":
            continue
        if i == j:
            if i > 0 and i - 1 in available:
                i -= 1
                m -= 1
            else:
                need(j < len(a) and j in available)
                j += 1
                n += 1
        need(all(v in available for v in range(i, j)))
        if parts and parts[-1][1] > i:
            x, y, h, k = parts.pop()
            need(y == i + 1 and k == m + 1)
            i, m = x, h
        parts.append((i, j, m, n))
    result = tuple(Edit(i, j, b[m:n]) for i, j, m, n in parts)
    need(apply(a, result) == b)
    return result


def apply(a, changes):
    position = 0
    out = []
    for each in changes:
        need(position <= each.start < each.stop <= len(a))
        out.extend(a[position : each.start])
        out.extend(each.replacement)
        position = each.stop
    return tuple(out) + tuple(a[position:])


def first(a, at, end, cursor):
    length = end - at
    for x in range(cursor, at):
        if a[x] == a[at] and a[x : x + length] == a[at:end]:
            return x
    return at


def marker(a, at, end, cursor, known):
    """The first hit for a marker must skip the last earlier competing start."""
    other = next(
        (
            x
            for x in range(at - 1, cursor - 1, -1)
            if a[x] == a[at] and a[x : x + end - at] == a[at:end]
        ),
        None,
    )
    if other is None:
        return ""
    forbidden = set(a[cursor:other])
    choices = [
        (len(a[k].encode()), -k, a[k])
        for k in range(other, at)
        if k in known and a[k].strip() and a[k] == a[k].rstrip() and a[k] not in forbidden
    ]
    if not choices:
        raise Refused("no visible marker")
    return min(choices)[2]


def chunks(a, changes, known, mode):
    need(mode in ("bare", "three", "grow", "marker"))
    # The complete file is visible to the editor. Only a sparse subset can be quoted.
    apply(a, changes)
    cursor = 0
    out = []
    for index, part in enumerate(changes):
        i, j = part.start, part.stop
        need(all(v in known for v in range(i, j)))
        need(
            all(
                type(s) is str and not any(c in s for c in ("\0", "\r", "\n"))
                for s in part.replacement
            )
        )
        lo = i
        hi = j
        header = ""
        if mode == "marker":
            header = marker(a, i, j, cursor, known)
        if mode in ("three", "grow"):
            bound = changes[index + 1].start if index + 1 < len(changes) else len(a)
            depth = 3 if mode == "three" else 8
            while lo > cursor and lo > i - depth and lo - 1 in known:
                lo -= 1
            while hi < bound and hi < j + depth and hi in known:
                hi += 1
            if mode == "grow":
                opts = [
                    (
                        i - l + r - j,
                        sum(len(a[v].encode()) + 2 for v in (*range(l, i), *range(j, r))),
                        i - l,
                        l,
                        r,
                    )
                    for l in range(lo, i + 1)
                    for r in range(j, hi + 1)
                ]
                choice = next(
                    ((l, r) for _, _, _, l, r in sorted(opts) if first(a, l, r, cursor) == l), None
                )
                if not choice:
                    raise Refused("no visible adjacent context")
                lo, hi = choice
        lines = ["@@" + (" " + header if header else "")]
        lines.extend(" " + v for v in a[lo:i])
        lines.extend("-" + v for v in a[i:j])
        lines.extend("+" + v for v in part.replacement)
        lines.extend(" " + v for v in a[j:hi])
        out.append(Chunk(lo, hi, header, tuple(lines), a[lo:i] + part.replacement + a[j:hi]))
        cursor = hi
    return tuple(out)


def simulate(a, sequence):
    position = 0
    edits = []
    for part in sequence:
        if part.header:
            position = a.index(part.header, position) + 1
        need(position <= part.start)
        point = first(a, part.start, part.stop, position)
        position = point + part.stop - part.start
        edits.append(Edit(point, position, part.new))
    return apply(a, edits)


def compile_patch(files, versions, available, edits, mode="marker"):
    """Return a native patch plus in-memory results. Do not apply to an unguarded live file."""
    need(files.keys() == edits.keys() == versions.keys() and bool(files))
    checks = {}
    out = ["*** Begin Patch"]
    markers = 0
    for p in sorted(files):
        need(re.fullmatch(r"[a-zA-Z0-9_@.+/-]+", p) and not set(p.split("/")) & {"", ".", ".."})
        need(sha256(files[p]).hexdigest() == versions[p] and edits[p])
        a = rows(files[p])
        known = available[p]
        need(all(type(k) is int and 0 <= k < len(a) and a[k] == v for k, v in known.items()))
        seq = chunks(a, edits[p], known, mode)
        got = simulate(a, seq)
        if mode in ("marker", "grow"):
            need(got == apply(a, edits[p]))
        checks[p] = "".join(row + "\n" for row in got).encode()
        out.append("*** Update File: " + p)
        for chunk in seq:
            markers += bool(chunk.header)
            out.extend(chunk.lines)
    return "\n".join([*out, "*** End Patch"]), checks, markers
