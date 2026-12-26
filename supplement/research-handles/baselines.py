"""Index the visible rows of each frozen view and choose lexical baselines."""

import json
import re
import sys
from collections import Counter
from math import log
from pathlib import Path
from statistics import mean

from handles import MODES, digest, lines, render


def terms(text):
    source = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return [s for s in re.findall(r"[a-z0-9]+", source.lower()) if len(s) >= 2]


def best(query, rows):
    """BM25 within one file, unit term weights, equal scores favor the first row."""
    tf = {n: Counter(terms(s)) for n, s in rows.items()}
    df = Counter(w for stats in tf.values() for w in stats)
    n = len(tf)
    avg = mean(sum(t.values()) for t in tf.values()) or 1
    q = list(dict.fromkeys(terms(query)))

    def score(i):
        counts = tf[i]
        offset = 1.2 * (0.25 + 0.75 * sum(counts.values()) / avg)
        return sum(
            log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
            * 2.2
            * counts[w]
            / (counts[w] + offset)
            for w in q
            if counts[w]
        )

    return max(tf, key=score)


def addresses(meta):
    return tuple(range(1, meta["head"] + 1)) + tuple(
        range(meta["tail_first"], meta["last"] + 1)
    )


def frozen(source):
    tasks = [json.loads(r) for r in source.read_text().splitlines()]
    result = []
    for t in tasks:
        body = t["source"]
        view = render(t["path"], body, "absolute")
        src = lines(body)
        head = body.count("\n", 0, 7875)
        tail_first = 2 + body.count("\n", 0, len(body) - 7875)
        row = {
            "key": t["key"],
            "question_sha": digest(t["question"]),
            "source_sha": digest(body),
            "head": head,
            "tail_first": tail_first,
            "last": len(src),
        }
        ns = addresses(row)
        assert ns == view.addresses
        nonempty = {n: src[n - 1] for n in ns if src[n - 1].strip()}
        lex = best(t["question"], nonempty)
        # Give each row one neighbor on either side when both are displayed.
        contexts = {
            n: "\n".join(nonempty.get(j, "") for j in (n - 1, n, n + 1))
            for n in nonempty
        }
        for mode in MODES:
            alternate = render(t["path"], body, mode)
            assert [v.partition("\t")[2] for v in lines(alternate.body)] == [
                v.partition("\t")[2] for v in lines(view.body)
            ]
            assert alternate.addresses == ns and len(set(alternate.names)) == len(ns)
            assert all(
                alternate.lookup(k) == i
                for k, i in zip(alternate.names, ns, strict=True)
            )
        row.update(
            first=next(iter(nonempty)),
            nonempty=len(nonempty),
            bm25=lex,
            bm25_neighbors=best(t["question"], contexts),
        )
        result.append(row)
    return result


if __name__ == "__main__":
    rows = frozen(Path(sys.argv[1]))
    print(json.dumps(rows, indent=2))
