"""Small source views for a failing example. No variables or exception payloads.

Use two PathRecorder instances in the calling thread. Limit them to trusted
code, a single currently authorized source and a controlled test invocation.
See README.md for eligibility and the shared output budget.
"""
from collections import Counter
import math
import re
import sys


class PathRecorder:
    """Count source lines and within-frame edges. Leave the trace slot as found."""
    def __init__(self, filename, limit=200_000):
        self.filename = filename
        self.limit = limit
        self.lines = Counter()
        self.edges = Counter()
        self.events = 0
        self.overflow = False
        self.active = False

    def _enter_frame(self, frame, event, arg):
        if self.overflow or frame.f_code.co_filename != self.filename:
            return
        prev = 0

        def local(f, event, _):
            nonlocal prev
            if self.overflow:
                return
            if event == "line":
                self.events += 1
                if self.events > self.limit:
                    self.overflow = True
                    self.edges.clear()
                    self.lines.clear()
                    return
                line = f.f_lineno
                self.lines[line] += 1
                if prev:
                    self.edges[prev, line] += 1
                prev = line
            return local
        return local

    def __enter__(self):
        if self.active or sys.gettrace() is not None:
            raise RuntimeError("trace slot is in use")
        self.active = True
        sys.settrace(self._enter_frame)
        return self

    def __exit__(self, typ, value, tb):
        sys.settrace(None)
        self.active = False


def words(text):
    parts = re.findall(r"[a-zA-Z][a-zA-Z0-9_]*", text.lower())
    return {p for s in parts for p in [s, *s.split("_")] if len(p) >= 3}


def lexical(lines, query):
    """Line IDF with a short triangular neighborhood and a modest literal bonus."""
    vocab = words(query)
    terms = [words(row) & vocab for row in lines]
    counts = Counter(w for row in terms for w in row)
    idf = {w: math.log((len(lines) + 1) / (n + 1)) for w, n in counts.items()}
    scores = [sum(idf[w] for w in sorted(row)) / (1 + len(lines[i]) / 100)
              for i, row in enumerate(terms)]
    values = [sum(scores[j] / (1 + abs(j-i)) for j in range(max(i-2, 0), min(i+3, len(lines))))
              for i in range(len(lines))]
    scale = max(max(values, default=0), 1)
    return [s / scale for s in values]


def anchors(source, issue, stack=(), bad=None, good=None):
    """Order likely neighborhoods. Ineligible traces fall back to source search."""
    lines = source.splitlines()
    lex = lexical(lines, issue)
    live = bool(bad and bad.lines and not bad.overflow)
    paired = live and good and good.lines and not good.overflow
    branch = set()
    if paired:
        # An edge on just one path can implicate a line visited on both.
        for a, b in set(bad.edges).symmetric_difference(good.edges):
            if a in bad.lines and a in good.lines:
                branch.add(a)
    weight = {n: 5 + (i + 1) / (len(stack) + 1)
              for i, n in enumerate(stack)}
    candidates = []
    for n, raw in enumerate(lines, start=1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        s = lex[n-1] * 3
        if live and n in bad.lines:
            s += 1
            if paired:
                s += (2 if n in branch else 0)
                s += abs(bad.lines[n] - good.lines[n]) / max(bad.lines[n], good.lines[n])
        if n in weight:
            s += weight[n]
        candidates.append((-s, n))
    return [n for _, n in sorted(candidates)]


def numbered(n, line):
    return f"{n:>4} | {line}\n"


def packet(source, issue, stack=(), bad=None, good=None, budget=2048):
    """Return at most budget UTF-8 bytes of verbatim numbered source."""
    if budget < 0:
        raise ValueError("negative budget")
    lines = source.splitlines()
    selected = {}
    left = budget
    for n in anchors(source, issue, stack, bad, good):
        if n in selected or any(m in selected for m in (n-2, n-1, n+1, n+2)):
            continue
        for d in (0, -1, 1, -2, 2, -3, 3, -4, 4, -5, 5, -6, 6, -7, 7):
            j = n + d
            if 1 <= j <= len(lines) and j not in selected:
                row = numbered(j, lines[j-1])
                size = len(row.encode())
                if size > left:
                    continue
                selected[j] = row
                left -= size
        if left < 10:
            break
    return "".join(selected[j] for j in sorted(selected))
