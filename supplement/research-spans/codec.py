"""Reversible edit history on caller-supplied immutable bytes.

The only output is data. No function resolves a path, writes a file or calls a tool.
"""

import json
import re
import zlib
from base64 import urlsafe_b64decode, urlsafe_b64encode
from bisect import bisect_left
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import cached_property
from hashlib import sha256

from cohort import unique

HEADER = "<|im_start|>assistant\n"
TAIL = "<|im_end|>\n"
LITERAL = ("literal", "splice", "runs", "deflate")
BOUND = ("span", "span_splice", "span_runs", "quote")
BLOB = ("blob", "blob_splice")
DIAGNOSTIC = ("bare", "bare_splice")
PACKETS = LITERAL + BOUND + BLOB + DIAGNOSTIC
ALL = ("native", *PACKETS, "shortened")


def require(condition):
    if not condition:
        raise ValueError("invalid edit history or incompatible snapshot")


def lf(s):
    return s.replace("\r\n", "\n").replace("\r", "\n")


def b64(payload):
    return urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")


def binding(path, raw):
    label = path.encode()
    return b64(
        sha256(b"edit1\0" + len(label).to_bytes(8, "big") + label + raw).digest()
    )


@dataclass(frozen=True)
class Snapshot:
    path: str
    raw: bytes

    def __post_init__(self):
        require(type(self.raw) is bytes and type(self.path) is str and bool(self.path))
        self.raw.decode("utf-8")

    @cached_property
    def text(self):
        return lf(self.raw.decode("utf-8"))

    @cached_property
    def key(self):
        return binding(self.path, self.raw)

    @cached_property
    def breaks(self):
        # Byte indices of LF in the normalized file at former CRLF positions.
        return tuple(
            m.start() - i for i, m in enumerate(re.finditer(b"\r\n", self.raw))
        )

    def offset(self, pos):
        require(type(pos) is int and 0 <= pos <= len(self.text))
        n = len(self.text[:pos].encode())
        return n + bisect_left(self.breaks, n)

    def interval(self, old):
        place = unique(self.text, old)
        require(place >= 0)
        return self.offset(place), self.offset(place + len(old))

    def resolve(self, start, end):
        require(
            type(start) is int
            and type(end) is int
            and 0 <= start < end <= len(self.raw)
        )
        old = lf(self.raw[start:end].decode())
        require(self.interval(old) == (start, end))
        return old

    def mapped_result(self, old, new):
        start, end = self.interval(old)
        return self.raw[:start] + new.encode() + self.raw[end:]


def common(left, right):
    return next(
        (i for i, (a, b) in enumerate(zip(left, right)) if a != b),
        min(len(left), len(right)),
    )


def slice_core(s, left, right):
    return s[left : len(s) - right]


def splice(old, new):
    p = common(old, new)
    s = common(old[p:][::-1], new[p:][::-1])
    return [
        len(old[:p].encode()),
        len(old[len(old) - s :].encode()),
        slice_core(new, p, s),
    ]


def restore_splice(old, plan):
    require(len(plan) == 3)
    p, q, middle = plan
    data = old.encode()
    require(
        type(p) is int
        and type(q) is int
        and type(middle) is str
        and 0 <= p
        and 0 <= q
        and p + q <= len(data)
    )
    return data[:p].decode() + middle + data[len(data) - q :].decode()


def copy_runs(old, new):
    """A stronger source-free control using several disjoint copies by line."""
    before = old.splitlines(keepends=True)
    after = new.splitlines(keepends=True)
    offsets = [0]
    for line in before:
        offsets.append(offsets[-1] + len(line.encode()))
    out = []
    start = 0
    for a, b, k in SequenceMatcher(
        None, before, after, autojunk=False
    ).get_matching_blocks():
        if b > start:
            out.append("".join(after[start:b]))
        if k:
            out.append([offsets[a], offsets[a + k]])
        start = b + k
    return {"runs": out}


def restore_runs(old, plan):
    require(list(plan) == ["runs"] and type(plan["runs"]) is list)
    data = old.encode()
    out = []
    last = 0
    for item in plan["runs"]:
        if isinstance(item, str):
            out.append(item)
        else:
            require(type(item) is list and len(item) == 2)
            a, b = item
            require(type(a) is int and type(b) is int and last <= a < b <= len(data))
            out.append(data[a:b].decode())
            last = b
    return "".join(out)


def shortest(text, old, new):
    """Greatest total common-end deletion keeping old nonempty and unique.

    Feasibility is downward closed. Extending a unique retained string by one
    genuine adjacent character cannot create a second occurrence.
    """
    require(unique(text, old) >= 0)
    p = common(old, new)
    q = common(old[::-1], new[::-1])
    ceiling = min(p + q, len(old) - 1, len(new))

    def witness(k):
        for left in range(min(p, k), max(0, k - q) - 1, -1):
            right = k - left
            if unique(text, slice_core(old, left, right)) >= 0:
                return left, right
        return None

    best = witness(ceiling)
    if best is not None:
        return best
    lo, hi = 0, ceiling
    best = (0, 0)
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        found = witness(mid)
        if found is not None:
            lo = mid
            best = found
        else:
            hi = mid
    return best


def expand_quote(text, plan, middle):
    _, left, right, core = plan
    require(type(left) is int and type(right) is int and left >= 0 and right >= 0)
    require(type(core) is str and type(middle) is str)
    pos = unique(text, core)
    tail = pos + len(core)
    require(left <= pos and tail + right <= len(text))
    prefix = text[pos - left : pos]
    suffix = text[tail : tail + right]
    return prefix + core + suffix, prefix + middle + suffix


def payload(prose, args):
    # ASCII prevents Unicode composition by the token encoder. Escape opening
    # angle brackets so payloads cannot contain the template's control tokens.
    return json.dumps(
        [prose, args], ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")


def packet(prose, args, deflate=False):
    text = payload(prose, args)
    wire = "edit1 " + text
    if deflate:
        wire = "edit1z " + b64(zlib.compress(text.encode("ascii"), level=9))
    return HEADER + wire + TAIL


def unpack(record, snapshot=None, *, old_blob=None, allow_unbound=False):
    """Decode a trusted host record. A reference requires its exact base."""
    require(record.startswith(HEADER) and record.endswith(TAIL))
    marker, space, body = record[len(HEADER) : -len(TAIL)].partition(" ")
    require(space and marker in {"edit1", "edit1z"})
    if marker == "edit1z":
        body = zlib.decompress(urlsafe_b64decode(body + "=" * (-len(body) % 4))).decode(
            "ascii"
        )
    prose, args = json.loads(body)
    require((prose is None or type(prose) is str) and type(args) is dict)
    require(args.get("command") == "str_replace" and type(args.get("path")) is str)
    old = args["old_str"]
    new = args["new_str"]
    if type(old) is list and len(old) == 1:
        require(type(old_blob) is bytes and old[0] == binding(args["path"], old_blob))
        old = old_blob.decode()
    elif type(old) is list:
        require(snapshot is not None and args["path"] == snapshot.path)
        require(len(old) in (3, 4))
        require(
            old[0] == snapshot.key
            or (allow_unbound and old[0] is None and len(old) == 3)
        )
        if len(old) == 3:
            old = snapshot.resolve(old[1], old[2])
        else:
            old, new = expand_quote(snapshot.text, old, new)
    require(type(old) is str and bool(old))
    if type(new) is list:
        new = restore_splice(old, new)
    elif type(new) is dict:
        new = restore_runs(old, new)
    require(type(new) is str)
    args["old_str"] = old
    args["new_str"] = new
    return prose, args


def prepare(snapshot, prose, args):
    """Build independent packets and a same-result, shorter literal edit."""
    require(args["path"] == snapshot.path and args["command"] == "str_replace")
    old, new = args["old_str"], args["new_str"]
    require(type(old) is str and type(new) is str)
    start, end = snapshot.interval(old)
    span = [snapshot.key, start, end]
    bare = [None, start, end]
    blob = [binding(snapshot.path, old.encode())]
    delta = splice(old, new)
    runs = copy_runs(old, new)
    left, right = shortest(snapshot.text, old, new)
    core_old = slice_core(old, left, right)
    core_new = slice_core(new, left, right)
    quote = [snapshot.key, left, right, core_old]

    def make(a, b, *, deflate=False):
        return packet(prose, dict(args, old_str=a, new_str=b), deflate)

    versions = {
        "literal": make(old, new),
        "splice": make(old, delta),
        "runs": make(old, runs),
        "deflate": make(old, new, deflate=True),
        "span": make(span, new),
        "span_splice": make(span, delta),
        "span_runs": make(span, runs),
        "quote": make(quote, core_new),
        "blob": make(blob, new),
        "blob_splice": make(blob, delta),
        "bare": make(bare, new),
        "bare_splice": make(bare, delta),
    }
    assert tuple(versions) == PACKETS
    return versions, dict(args, old_str=core_old, new_str=core_new), (left, right)
