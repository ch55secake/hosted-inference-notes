"""A bounded read planner and renderer. This module opens no files or sockets.

A host supplies one authorized immutable source view, after checking every
logical request. Collect and account for each receipt separately on return.
"""

import json
from dataclasses import dataclass
from pathlib import PurePosixPath

CAP = 4 * 1024 * 1024
POLICIES = ("single", "exact", "whole", "path", "vector", "shared")
NON_TEXT = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".ico",
    ".pdf",
    ".ipynb",
}


def wire(items):
    return json.dumps(
        items, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()


def legal(path):
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        return False
    p = PurePosixPath(path)
    return (
        len(p.parts) > 1
        and ".." not in p.parts
        and str(p) == path
        and p.suffix.lower() not in NON_TEXT
        and all(ord(c) >= 32 and ord(c) != 127 for c in path)
    )


@dataclass(frozen=True)
class Read:
    key: str
    path: str
    offset: int | None = None
    limit: int | None = None

    def __post_init__(self):
        if not isinstance(self.key, str) or not self.key or not legal(self.path):
            raise ValueError("unsupported ID or path")
        if self.offset is not None and (
            type(self.offset) is not int or self.offset < 1
        ):
            raise ValueError("bad starting row")
        if self.limit is not None and (
            type(self.limit) is not int or not 1 <= self.limit <= 2000
        ):
            raise ValueError("bad line limit")

    @property
    def whole(self):
        return self.offset is self.limit is None

    @property
    def args(self):
        return self.path, self.offset, self.limit

    @property
    def start(self):
        return self.offset or 1

    @property
    def count(self):
        return self.limit or 2000

    @property
    def request(self):
        return [self.key, *self.args]


def groups(reads, policy="shared", width=8):
    """Partition into groups using requests only. Preserve first appearance."""
    if policy not in POLICIES or type(width) is not int or width < 1:
        raise ValueError("bad policy or width")
    if len({r.key for r in reads}) != len(reads):
        raise ValueError("duplicate ID")
    out = []
    for base in range(0, len(reads), width):
        clusters = {}
        for r in reads[base : base + width]:
            if policy == "single":
                name = r.key
            elif policy in ("vector", "shared") or (
                policy in ("whole", "path") and r.whole
            ):
                name = None
            elif policy == "path":
                name = r.path
            else:
                name = r.args
            clusters.setdefault(name, []).append(r)
        out.extend(clusters.values())
    return out


def distinct(group):
    """Represent exact duplicates by their first item, retaining separate logical IDs."""
    seen = {}
    for r in group:
        seen.setdefault(r.args, r)
    return list(seen.values())


def select_rows(read, lines):
    rows = lines[read.start - 1 : read.start - 1 + read.count]
    if not rows:
        raise ValueError("out of range")
    return [read.key, len(lines), "\n".join(rows)]


def serve(requests, authorize, load, shared=True, *, encoded=False, map_load=map):
    """Execute a single request on an already pinned, bounded text snapshot.

    authorize(Read) is called on every logical item without deduplication.
    load(path) must return ordinary text, or raise. Authorization, audit,
    snapshot scope and resource limits remain the embedding service's job.
    """
    if not requests or len({r.key for r in requests}) != len(requests):
        raise ValueError("need distinct requests")
    for r in requests:
        if authorize(r) is not True:
            raise PermissionError("not authorized")
    representatives = distinct(requests)
    keys = [r.path if shared else r.key for r in representatives]
    targets = {k: r.path for k, r in zip(keys, representatives, strict=True)}
    cache = {}
    for key, text in zip(targets, map_load(load, targets.values()), strict=True):
        if not isinstance(text, str) or "\x00" in text or "\r" in text:
            raise ValueError("unsupported content")
        cache[key] = text.split("\n")
    responses = [
        select_rows(r, cache[k]) for r, k in zip(representatives, keys, strict=True)
    ]
    data = wire(responses)
    if len(data) > CAP:
        raise ValueError("oversize group")
    return data if encoded else responses


def decode(group, items, *, whole_only=False):
    """Verify ownership and line consistency and expand duplicate requests by ID."""
    expected = distinct(group)
    if isinstance(items, bytes):
        if len(items) > CAP:
            raise ValueError("oversized wire response")
        items = json.loads(items)
    elif len(wire(items)) > CAP:
        raise ValueError("oversized group")
    if not isinstance(items, list) or len(items) != len(expected):
        raise ValueError("malformed or oversized response")
    facts = {}
    by_args = {}
    for r, row in zip(expected, items, strict=True):
        if not isinstance(row, list) or len(row) != 3 or row[0] != r.key:
            raise ValueError("unexpected item")
        _, total, body = row
        if not (
            type(total) is int
            and total >= r.start
            and isinstance(body, str)
            and "\x00" not in body
            and "\r" not in body
        ):
            raise ValueError("unsupported payload")
        lines = body.split("\n")
        if len(lines) != min(r.count, total - r.start + 1):
            raise ValueError("incorrect range")
        if whole_only and r.whole and len(lines) != total:
            raise ValueError("partial whole-file response")
        known, seen = facts.setdefault(r.path, (total, {}))
        if known != total:
            raise ValueError("conflicting lengths")
        for i, line in enumerate(lines, r.start):
            if seen.setdefault(i, line) != line:
                raise ValueError("conflicting rows")
        by_args[r.args] = (total, body)
    return {r.key: by_args[r.args] for r in group}


def render(read, total, body):
    """Reconstruct both the raw numbered receipt and the ATIF v1 representation."""
    lines = body.split("\n")
    numbered = "\n".join(f"{n}\t{line}" for n, line in enumerate(lines, read.start))
    meta = {
        "type": "text",
        "file": {
            "filePath": read.path,
            "content": body,
            "numLines": len(lines),
            "startLine": read.start,
            "totalLines": total,
        },
    }
    raw = {"tool_use_id": read.key, "type": "tool_result", "content": numbered}
    content = (
        numbered.strip() + "\n\n[metadata] " + json.dumps(meta, ensure_ascii=False)
    )
    return content, meta, raw


def dispatch(reads, send, *, policy="shared", width=8):
    """Invoke a service callback per vector, yielding ordered individual records.

    send(group, same_path_reuse) processes the intact logical requests,
    including duplicates, and returns one response for each distinct
    argument tuple. Stop on any error. A caller can route a rejected group
    through its normal individual permission and error handling path.
    """
    ordered = {}
    for group in groups(reads, policy, width):
        reply = send(group, policy in ("path", "shared"))
        values = decode(group, reply, whole_only=policy in ("whole", "path"))
        for r in group:
            ordered[r.key] = render(r, *values[r.key])
    return [ordered[r.key] for r in reads]
