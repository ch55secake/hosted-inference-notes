"""Exploratory policies with no issue-specific hand-written program."""

import re
from investigation import Packet, query, render, b, require


def hits(tree, locations, known=(), limit=8192):
    require(type(limit) is int and 0 <= limit <= 65536)
    rank = {}
    for p, i in sorted(set(locations)):
        if p not in tree or not 1 <= i <= len(tree[p]):
            continue
        for j in range(max(1, i - 64), min(len(tree[p]), i + 72) + 1):
            rank[p, j] = min(rank.get((p, j), 10**9), abs(j - i))
    seen = set(known)
    n = 0
    kept = set()
    paths = set()
    for p, i in sorted(rank, key=lambda k: (rank[k], k)):
        if (p, i) in seen:
            continue
        cost = b(str(i) + ": " + tree[p][i - 1] + "\n") + (0 if p in paths else b("@ " + p + "\n"))
        if n + cost <= limit:
            n += cost
            kept.add((p, i))
            paths.add(p)
    body = render(tree, kept)
    require(b(body) == n <= limit)
    return Packet(body, frozenset(kept), 0, len(set(locations)), 0)


def automatic(tree, issue):
    words = list(
        dict.fromkeys(
            t.casefold() for t in re.findall(r"[A-Za-z_][A-Za-z_0-9]*", issue) if 4 <= len(t) <= 100
        )
    )
    require(len(words) <= 4096)
    text = [v.casefold() for file in tree.values() for v in file]
    found = {t: sum(t in s for s in text) for t in words}
    return sorted([t for t in words if found[t]], key=lambda t: (found[t], -len(t)))[:8]


def auto_query(tree, identifiers, known, limit):
    if not identifiers:
        return Packet("", frozenset(), 0, 0, 0)
    return query(tree, identifiers, known, limit, "primary")
