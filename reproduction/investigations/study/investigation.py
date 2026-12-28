"""Read-only literal search and bounded source delivery on an approved in-memory tree.

Use an already authorized mapping of relative paths to lists of text rows. No shell,
dynamic evaluation, filesystem resolution, execution of input, or external calls.
Each plan row lists literal alternatives separated by | and a fallback after ;.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from bisect import bisect_left
from typing import NamedTuple

LIMIT = 8192
PATH = re.compile(r"^[a-zA-Z0-9_@.+-][a-zA-Z0-9_@.+/-]{0,255}$")
DECL = re.compile(
    r"^(?:(?:pub|public|private|static|export|default|async|unsafe|const|var|let|impl|extern)\s+)*(?:def |func |function |fn |class |struct |macro_rules!|impl[\s<])"
)


def require(cond):
    if not cond:
        raise ValueError("unsupported input")


def b(s):
    return len(s.encode("utf8"))


def validate(tree, plan, limit):
    require(type(limit) is int and 0 <= limit <= 65536)
    require(type(plan) is list and 1 <= len(plan) <= 8)
    for part in plan:
        require(type(part) is str and 1 <= b(part) <= 256 and all(k.isprintable() for k in part))
        require(part.count(";") <= 1 and all(0 < b(s) <= 100 for s in re.split(r"[;|]", part)))
        require(len(part.split("|")) <= 16)
    require(type(tree) is dict and 0 < len(tree) <= 512)
    size = lines = 0
    for p, rows in tree.items():
        require(type(p) is str and PATH.fullmatch(p) and not set(p.split("/")) & {"", "..", "."})
        require(type(rows) in (list, tuple))
        for r in rows:
            require(type(r) is str and not any(c in r for c in ("\r", "\n", "\0")))
            size += b(r) + 1
            lines += 1
            require(size <= 4 * 1024 * 1024 and lines <= 150000)


class Packet(NamedTuple):
    body: str
    rows: frozenset
    fallback: int
    matched: int
    new_hits: int


def tokens(tree, plan):
    idx = {(p, i): s.casefold() for p in sorted(tree) for i, s in enumerate(tree[p], 1)}
    for expr in plan:
        a, _, c = expr.casefold().partition(";")
        keys = a.split("|")
        alt = c.split("|") if c else []
        first = []
        backup = []
        for pos, s in idx.items():
            if any(k in s for k in keys):
                first.append(pos)
            if any(k in s for k in alt):
                backup.append(pos)
        yield first, backup


def ordered(tree, plan, mode):
    groups = list(tokens(tree, plan))
    fallback = sum(not a and bool(c) for a, c in groups)
    if mode in ("plain", "all", "flat"):
        hits = [sorted(set(a + c)) for a, c in groups]
        fallback = 0
    elif mode == "primary":
        hits = [a for a, c in groups]
        fallback = 0
    elif mode in ("branch", "balanced"):
        hits = [a or c for a, c in groups]
    else:
        raise ValueError("unknown method")
    anchors = defaultdict(set)
    for k, items in enumerate(hits):
        for pos in items:
            anchors[pos].add(k)
    if mode == "plain":
        # Context of 12 before and after each union hit in ordinary path order.
        pool = set()
        for p, i in anchors:
            pool.update((p, j) for j in range(max(1, i - 12), min(len(tree[p]), i + 12) + 1))
        return sorted(pool), fallback, set(anchors)
    weight = {}
    for (p, i), gs in anchors.items():
        s = tree[p][i - 1].strip()
        score = 8
        if mode not in ("balanced", "flat"):
            score += 5 * bool(DECL.match(s.casefold())) + 2 * (len(gs) > 1) + 3 * (0 in gs)
            score -= 5 * s.startswith(("//", "/*", "* ", "# ", ">>>", ".. "))
            score -= 2 * (b(s) > 220)
            # Give a rare literal more space than a very common one.
            score += max(5 - min(5, len(hits[k]) // 3) for k in gs)
        weight[p, i] = score
    rank = {}
    for (p, i), w in weight.items():
        for j in range(max(1, i - 64), min(len(tree[p]), i + 72) + 1):
            distance = abs(i - j)
            if mode in ("balanced", "flat"):
                penalty = distance
            else:
                penalty = ((distance * 4 + (2 if j < i else 0) + 4) * 256) // w
            rank[p, j] = min(rank.get((p, j), 10**9), penalty)
    return sorted(rank, key=lambda x: (rank[x], x)), fallback, set(anchors)


def render(tree, selected):
    out = []
    last = None
    for path, i in sorted(selected):
        if last != path:
            out.append("@ " + path + "\n")
        out.append(str(i) + ": " + tree[path][i - 1] + "\n")
        last = path
    return "".join(out)


def query(tree, plan, known=(), limit=LIMIT, mode="branch"):
    validate(tree, plan, limit)
    prior = set(known)
    ordered_rows, back, anchors = ordered(tree, plan, mode)
    n = 0
    kept = set()
    paths = set()
    for p, i in ordered_rows:
        if (p, i) in prior:
            continue
        cost = b(str(i) + ": " + tree[p][i - 1] + "\n")
        if p not in paths:
            cost += b("@ " + p + "\n")
        if n + cost > limit:
            continue
        n += cost
        kept.add((p, i))
        paths.add(p)
    body = render(tree, kept)
    assert b(body) == n <= limit
    return Packet(body, frozenset(kept), back, len(anchors), len(kept & anchors))
