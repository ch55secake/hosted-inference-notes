"""Record when whole peer targets become visible. No source execution."""

import re
from dataclasses import dataclass, replace

from normalize import equal_hash, groups
from patches import parse_diff
from query import kind, probable


def expanded(t):
    seq = groups(t)
    if seq is None:
        return None
    return [
        replace(q, kind=kind(q.command)) if q.command and q.kind != "last" else q
        for q in seq
    ]


def grade(row, t):
    if row["resolved"] is None:
        return "missing"
    if row["resolved"] != 1:
        return "not_solved"
    if t["evaluation"].get("evaluation_matches_selected") is not True:
        return "selection"
    if (
        not equal_hash(row)
        or t["normalization"].get("model_patch_changed_by_redaction") is not False
    ):
        return "unconfirmed"
    return parse_diff(row["model_patch"])


def stops(seq):
    # The unpaired terminal request always remains on the main path.
    final = len(seq) - 1
    first = lambda f: next((i for i in range(final) if f(seq[i])), final)
    return dict(
        opaque=first(lambda q: not q.lookup),
        explicit=first(lambda q: q.kind == "mutation"),
        interpreter=first(lambda q: q.kind in ("mutation", "code", "named")),
        probable=first(probable),
    )


def prefix(seq, k):
    positions = [i + 1 for i, q in enumerate(seq[:k]) if q.lookup]
    tail = []
    i = k
    while i > 0 and seq[i - 1].lookup:
        tail.append(i)
        i -= 1
    return positions, tail[::-1]


NUM = re.compile(r"^[ \t]{0,16}[0-9]{1,9}(?:\t|:|-)")


def lines(text, numbered=False):
    rows = text.replace("\r\n", "\n").split("\n")
    if numbered:
        rows = [NUM.sub("", r, count=1) for r in rows]
    return tuple(rows)


def lineblock(rows):
    return "\n" + "\n".join(rows) + "\n"


def signature(block):
    return frozenset(x for x in block.deleted + block.anchors if x.strip())


@dataclass(frozen=True, slots=True)
class When:
    file: int | None
    site: int | None
    anchor: int | None
    literal: int | None
    complete: int | None
    bound: int | None
    substantive: int | None


def best(results):
    def earliest(key):
        return min(
            (getattr(q, key) for q in results if getattr(q, key) is not None),
            default=None,
        )

    return When(*(earliest(key) for key in When.__slots__))


def latest(values):
    items = list(values)
    return max(items) if items and None not in items else None


def tokens_for_path(path):
    return re.compile(
        r"(?<![a-zA-Z0-9_@.+-])" + re.escape(path) + r"(?![a-zA-Z0-9_@.+/-])"
    )


class Index:
    """Build first-hit positions once per prefix for a finite set of labels."""

    def __init__(self, targets):
        self.blocks = {b for t in targets for b in t.blocks}
        self.rx = {b.path: tokens_for_path(b.path) for b in self.blocks}
        self.lines = {x for b in self.blocks for x in signature(b)}
        self.old = {b: lineblock(b.rows) for b in self.blocks}
        self.paths = {}
        self.exact = {}
        self.normal = {}
        self.linked = {}
        self.seen = {}

    def add(self, step, command, output, isview=False):
        # Preserve line boundaries and never splice across receipts.
        token = command + "\n" + output
        co = set()
        for path, rx in self.rx.items():
            if path in token and rx.search(token):
                self.paths.setdefault(path, step)
                if isview and rx.search(command):
                    co.add(path)
        if not output:
            return
        original = lines(output)
        alternate = lines(output, True)
        raw = lineblock(original)
        num = lineblock(alternate) if alternate != original else None
        for x in self.lines.intersection(original + alternate):
            self.seen.setdefault(x, step)
        for b, key in self.old.items():
            if b in self.exact and b in self.linked:
                continue
            if key in raw:
                self.exact.setdefault(b, step)
            elif not num or key not in num:
                continue
            self.normal.setdefault(b, step)
            if b.path in co:
                self.linked.setdefault(b, step)

    def score(self, target):
        file = latest(self.paths.get(p) for p in target.paths)

        def all_seen(lookup):
            return latest([file] + [lookup.get(b) for b in target.blocks])

        literal, complete, bound = map(all_seen, (self.exact, self.normal, self.linked))
        anchors = [signature(b) for b in target.blocks]
        rows = set.union(set(), *anchors)
        site = (
            latest([file] + [self.seen.get(x) for x in rows]) if all(anchors) else None
        )
        anchor = (
            latest([file] + [self.seen.get(x) for x in rows if len(x.strip()) >= 8])
            if all(any(len(x.strip()) >= 8 for x in r) for r in anchors)
            else None
        )
        assert literal is None or complete is not None and complete <= literal
        assert bound is None or complete is not None and complete <= bound
        return When(
            file,
            site,
            anchor,
            literal,
            complete,
            bound,
            complete if target.strong else None,
        )


def scan(question, seq, targets, limit=None, source_only=False):
    targets = list(set(targets))
    if not targets:
        return {}
    ix = Index(targets)
    ix.add(0, "", question)
    for k, q in enumerate(seq[:limit], 1):
        if q.kind == "last":
            break
        if source_only and not q.lookup:
            continue
        output = q.result if q.matched and q.full and q.passed else ""
        ix.add(k, q.command, output, q.lookup and q.kind == "view")
    return {t: ix.score(t) for t in targets}
