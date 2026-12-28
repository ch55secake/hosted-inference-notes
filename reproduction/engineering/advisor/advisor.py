"""Read-only ambiguity test for one bounded exact OpenCode-style file update.

Portable Python 3.10+ and standard library only. Run python3 -ISB advisor.py
with one UTF-8 JSON object on stdin. Exit 0 unique_result, 1 ambiguous, 2 abstain.
No caller-provided file or path is ever opened. No source text is returned.
"""
from dataclasses import dataclass
import json
import re
import sys


MAX_INPUT = 1_048_576
MAX_SOURCE_ROWS = 32_768
MAX_PATCH_ROWS = 4_096
MAX_ROW_BYTES = 16_384
MAX_HUNKS = 128
MAX_LABEL = 255
FORBIDDEN = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\ufeff\u2028\u2029]")
COMPONENT = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*")
UNIFIED = re.compile(r"^@@ -[0-9]+(?:,[0-9]+)? \+[0-9]+(?:,[0-9]+)? @@")
# ECMAScript trimEnd whitespace left after filtering forbidden characters.
HEADER_WS = " \t\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000"


class Abstain(Exception):
    """Only fixed, non-input reason codes are supplied to this exception."""


@dataclass(frozen=True)
class Piece:
    old: tuple
    new: tuple
    hunk: int
    end: bool = False
    hint: bool = False


def decode_request(data):
    """Read a flat string map. Avoid recursively decoding arbitrary JSON structures."""
    if len(data) > MAX_INPUT:
        raise Abstain("size_limit")
    text = data.decode("utf-8")
    decoder = json.JSONDecoder()
    pos = 0

    def skip():
        nonlocal pos
        while pos < len(text) and text[pos] in " \t\r\n":
            pos += 1

    def take(token):
        nonlocal pos
        skip()
        if not text.startswith(token, pos):
            raise Abstain("invalid_input")
        pos += 1

    def string():
        nonlocal pos
        skip()
        if not text.startswith('"', pos):
            raise Abstain("invalid_input")
        value, pos = decoder.raw_decode(text, pos)
        return value

    take("{")
    fields = {}
    for index in range(3):
        if index:
            take(",")
        key = string()
        if key not in ("source", "patch", "path") or key in fields:
            raise Abstain("invalid_input")
        take(":")
        fields[key] = string()
        skip()
        if text.startswith("}", pos):
            break
    take("}")
    skip()
    if pos != len(text) or "source" not in fields or "patch" not in fields:
        raise Abstain("invalid_input")
    return fields


def split_rows(text, limit):
    # Split only on LF. A terminating LF ends the last row. An extra LF represents a blank row.
    count = text.count("\n") + int(bool(text) and not text.endswith("\n"))
    if count > limit:
        raise Abstain("size_limit")
    rows = text.split("\n")
    if rows[-1] == "":
        rows.pop()
    if any(len(row.encode("utf-8")) > MAX_ROW_BYTES for row in rows):
        raise Abstain("size_limit")
    return tuple(rows)


def parse(patch, path):
    """Admit exactly one update. Explicit @@ markers and at least one +/- row per patch."""
    lines = split_rows(patch, MAX_PATCH_ROWS)
    if (len(lines) < 5 or lines[0] != "*** Begin Patch" or lines[-1] != "*** End Patch"
            or not lines[1].startswith("*** Update File: ")):
        raise Abstain("unsupported_patch")
    name = lines[1][len("*** Update File: "):]
    if len(name) > MAX_LABEL or not all(COMPONENT.fullmatch(f) for f in name.split("/")):
        raise Abstain("unsupported_label")
    if path is not None and path != name:
        raise Abstain("label_mismatch")

    parts = []
    any_change = False
    pos, end, hunk = 2, len(lines) - 1, 0
    while pos < end:
        header = lines[pos].rstrip(HEADER_WS)
        if (header != "@@" and not header.startswith("@@ ")) or UNIFIED.match(header):
            raise Abstain("unsupported_patch")
        hunk += 1
        if hunk > MAX_HUNKS:
            raise Abstain("size_limit")
        if header != "@@":
            literal = (header[3:],)
            parts.append(Piece(literal, literal, hunk, hint=True))
        pos += 1
        old, new = [], []
        changed, eof = False, False
        while pos < end and not lines[pos].startswith("@@"):
            line = lines[pos]
            pos += 1
            if line == "*** End of File":
                if pos != end or not old:
                    raise Abstain("unsupported_patch")
                eof = True
                break
            if not line or line.startswith(" "):
                old.append(line[1:])
                new.append(line[1:])
            elif line.startswith("-"):
                old.append(line[1:])
                changed = True
            elif line.startswith("+"):
                new.append(line[1:])
                changed = True
            else:
                raise Abstain("unsupported_patch")
        if not old and not new:
            raise Abstain("unsupported_patch")
        any_change = any_change or changed
        if old:
            parts.append(Piece(tuple(old), tuple(new), hunk, end=eof))
        # An addition-only body is a fixed append. Its optional header still consumes a row.
    if not any_change:
        raise Abstain("unsupported_patch")
    return parts


def positions(rows, old, low, high, back=False):
    """KMP over the inclusive range of starts, optionally in decreasing order."""
    m = len(old)
    if low > high:
        return
    word = old[::-1] if back else old
    fail = prefix_lengths(word)
    indices = range(high+m-1, low-1, -1) if back else range(low, high+m)
    k = 0
    for j in indices:
        while k and rows[j] != word[k]:
            k = fail[k-1]
        if rows[j] == word[k]:
            k += 1
        if k == m:
            yield j if back else j-m+1
            k = fail[k-1]


def prefix_lengths(word):
    fail = [0] * len(word)
    k = 0
    for j in range(1, len(word)):
        while k and word[j] != word[k]:
            k = fail[k-1]
        if word[j] == word[k]:
            k += 1
        fail[j] = k
    return fail


def limits(rows, parts):
    n = len(rows)
    left, right = [], []
    cursor = 0
    for p in parts:
        high = n-len(p.old)
        low = max(cursor, high) if p.end else cursor
        i = next(positions(rows, p.old, low, high), None)
        if i is None:
            raise Abstain("no_exact_placement")
        left.append(i)
        cursor = i+len(p.old)
    cursor = n
    for p in reversed(parts):
        high = cursor-len(p.old)
        low = n-len(p.old) if p.end else 0
        j = next(positions(rows, p.old, low, high, True), None)
        if j is None:
            raise Abstain("no_exact_placement")
        right.append(j)
        cursor = j
    right.reverse()
    return left, right


def root_length(word):
    period = len(word)-prefix_lengths(word)[-1]
    return period if len(word) % period == 0 else len(word)


def choose(rows, parts, left, right):
    """Last coordinate with a possible different output. Linear in row comparisons.

    For an endpoint tie, the longer block must be H followed by the shorter.
    Source rows between extreme starts must be copies of the primitive root of H.
    Consecutive candidate intervals have their ends ordered the same way as
    their starts. On an overlap with a verified interval of period p, checking
    p+r symbols suffices for agreement with the new period r.
    """
    start, previous = len(rows), 0
    for k in range(len(parts)-1, -1, -1):
        lo, hi = left[k], right[k]
        a, b = parts[k].old, parts[k].new
        if lo == hi or a == b:
            continue
        short, long = (a,b) if len(a)<len(b) else (b,a)
        delta = len(long) - len(short)
        if not delta or long[delta:] != short:
            return k, hi
        r = root_length(long[:delta])
        if (hi-lo) % r:
            return k, hi
        stop = min(hi, start + previous + r)
        for j in range(lo, stop):
            if rows[j] != long[(j-lo) % r]:
                return k, hi
        start, previous = lo, r
        # A non-aligned occurrence must start in the first period as well.
        # Two different primitive rotations cannot share r-1 starting rows.
        if r >= len(a)+2:
            j = next(positions(rows, a, lo+1, lo+r-1), None)
            if j is not None:
                return k, j
    return None


def examine(source, patch, path=None):
    if (not isinstance(source, str) or not isinstance(patch, str)
            or (path is not None and not isinstance(path, str))):
        raise Abstain("invalid_input")
    texts = (source, patch, path or "")
    if sum(map(len, texts)) > MAX_INPUT or sum(len(x.encode("utf-8")) for x in texts) > MAX_INPUT:
        raise Abstain("size_limit")
    if any(FORBIDDEN.search(text) for text in texts):
        raise Abstain("unsupported_text")
    rows = split_rows(source, MAX_SOURCE_ROWS)
    parts = parse(patch, path)
    left, right = limits(rows, parts)
    decision = choose(rows, parts, left, right)
    if decision is None:
        mobile = any(not p.hint and l != h for p,l,h in zip(parts,left,right))
        return {"status":"unique_result", "body_starts_unique":not mobile}
    k, other = decision
    # Earlier pieces choose greedy starts. Later pieces choose latest starts.
    # Every later coordinate leaves output unchanged, so the first result matches native greedy.
    return {"status":"ambiguous", "witness":{"hunk":parts[k].hunk, "starts":[left[k]+1, other+1]}}


def consult(data):
    """Consume a bounded UTF-8 request and return only a structured verdict."""
    try:
        return examine(**decode_request(data))
    except Abstain as exc:
        return {"status":"abstain", "reason":exc.args[0]}
    except (UnicodeError, json.JSONDecodeError):
        return {"status":"abstain", "reason":"invalid_input"}
    except Exception:
        return {"status":"abstain", "reason":"internal_error"}


def main():
    if len(sys.argv) != 1:
        result = {"status":"abstain", "reason":"arguments"}
    else:
        try:
            result = consult(sys.stdin.buffer.read(MAX_INPUT+1))
        except OSError:
            result = {"status":"abstain", "reason":"input_error"}
    print(json.dumps(result, separators=(",", ":")))
    return {"unique_result":0, "ambiguous":1, "abstain":2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
