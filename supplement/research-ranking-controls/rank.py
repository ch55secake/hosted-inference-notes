"""Label-blind top-five predictions using only the issue and nonblank source rows."""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from math import log
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-ranking"))
import views

PACKETS = (
    "cbde165a1fa549f2d817881fe1d6508cd29329e94e063d48d24a78ee8608e182",
    "58f7fb7fa33e112ea3e98f8ba78a401d3df2cf2e8c138e89d64f8e7b0fbec1b8",
)
MODES = ("bm25", "names", "context", "coverage", "short_coverage")
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+")
MIXED = re.compile(r"[a-z][A-Z]")


def identifiers(text):
    """Case-fold intact names and give one feature to each adjacent pair."""
    for line in text.split("\n"):
        previous = None
        for match in WORD.finditer(line):
            raw = match.group()
            if len(raw) < 2:
                continue
            name = raw.lower()
            i, j = match.span()
            cue = (
                "_" in raw
                or MIXED.search(raw)
                or (i > 0 and line[i - 1] in (".", chr(96)))
                or line[j : j + 1] == "("
            )
            yield ("name", name), 2 if cue else 1
            if previous is not None:
                yield ("pair", previous, name), 1
            previous = name


def pieces(text):
    for term in views.terms(text):
        yield ("piece", term), 1


def contributions(question, rows, tokenize):
    """One BM25 value per matching query feature. Query duplicates use max weight."""
    stats = {n: Counter(t for t, _ in tokenize(body)) for n, body in rows.items()}
    df = Counter(t for terms in stats.values() for t in terms)
    avg = mean(sum(c.values()) for c in stats.values()) or 1
    weights = {}
    for t, w in tokenize(question):
        weights[t] = max(weights.get(t, 0), w)
    size = len(stats)
    matched = {
        t: log(1 + (size - df[t] + 0.5) / (df[t] + 0.5)) for t in weights if df[t]
    }
    out = {}
    for n, c in stats.items():
        offset = 1.2 * (0.25 + 0.75 * sum(c.values()) / avg)
        out[n] = {
            t: weights[t] * (idf * 2.2 * c[t] / (c[t] + offset))
            for t, idf in matched.items()
            if c[t]
        }
    return out


def ranked(vectors):
    return sorted(vectors, key=lambda n: (-sum(vectors[n].values()), n))


def direct(question, rows, split):
    combined = {i: {} for i in rows}
    for channel in (split, contributions(question, rows, identifiers)):
        scale = max(sum(scores.values()) for scores in channel.values()) or 1
        for i, scores in channel.items():
            combined[i].update((t, value / scale) for t, value in scores.items())
    for i, text in rows.items():
        line = text.strip()
        if len(line) >= 12 and line in question:
            combined[i][("copy", line)] = 0.5
    return combined


def surroundings(center):
    """Original absolute adjacency. Never jump across blank lines or a clipped seam."""
    out = {}
    for n, vec in center.items():
        scores = defaultdict(float, vec)
        for j in (n - 1, n + 1):
            for t, x in center.get(j, {}).items():
                scores[t] += 0.25 * x
        out[n] = dict(scores)
    return out


def cover(vectors, allowed, limit=5):
    """Greedy total relevance plus the best match for each separate feature."""
    best = {}
    order = []
    pool = list(allowed)
    raw = {n: sum(vectors[n].values()) for n in pool}

    def gain(n):
        return raw[n] + sum(
            max(0.0, x - best.get(t, 0.0)) for t, x in vectors[n].items()
        )

    while pool and len(order) < limit:
        pick = max(pool, key=lambda n: (gain(n), -n))
        order.append(pick)
        pool.remove(pick)
        for t, x in vectors[pick].items():
            best[t] = max(best.get(t, 0.0), x)
    return order


def predictions(question, rows):
    assert len(rows) >= 5 and list(rows) == sorted(rows)
    baseline = views.lexical(question, rows)
    allowed = views.subset(rows, baseline)
    split = contributions(question, rows, pieces)
    assert ranked(split) == baseline
    names = direct(question, rows, split)
    context = surroundings(names)
    top = [
        baseline[:5],
        ranked(names)[:5],
        ranked(context)[:5],
        cover(context, rows),
        cover(context, allowed),
    ]
    assert len(top) == len(MODES) and top[2][0] == top[3][0]
    for item in top:
        assert len(item) == len(set(item)) == 5 and set(item) <= rows.keys()
    assert set(top[4]) <= set(allowed)
    return [len(rows), len(allowed), *top]


def packets(paths):
    """Only unlabeled packets. This reader never opens target or model files."""
    for path, expected in zip(paths, PACKETS, strict=True):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    tasks = views.sequence(paths)
    old = {json.loads(line)["key"] for line in paths[0].read_bytes().splitlines()}
    assert len(old) == 144
    return [(int(task["key"] not in old), task) for task in tasks]


def run(paths):
    for index, (part, task) in enumerate(packets(paths)):
        rows, _ = views.visible(task)
        yield [index, part, *predictions(task["question"], rows)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packets", nargs=2, type=Path, metavar="TASKS")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    for prediction in run(args.packets):
        print(json.dumps(prediction, separators=(",", ":")))
