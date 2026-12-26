"""Independent reconstruction of four line decisions and lexical recovery.

The optional local audit reconstructs every matched name and row score
from the raw conversations. The default consumes numeric records only.
"""

import argparse
import json
import math
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DICTIONARY = (ROOT / "labels.txt").read_text().splitlines()
MODES = ("absolute", "relative", "column", "dictionary")


def rows(path):
    return list(map(json.loads, path.read_bytes().splitlines()))


def digest(s):
    return sha256(s.encode()).hexdigest()


def target(word, numbers, mode):
    if word is None:
        return None
    name = word.strip()
    if mode == "column":
        if not re.fullmatch("[A-Z]{1,3}", name):
            return None
        rank = 0
        for c in name:
            rank = rank * 26 + ord(c) - ord("A") + 1
    elif mode == "dictionary":
        if name not in DICTIONARY:
            return None
        rank = DICTIONARY.index(name) + 1
    else:
        if not re.fullmatch("[1-9][0-9]{0,6}", name):
            return None
        rank = int(name)
        if mode == "absolute":
            return rank if rank in numbers else None
        assert mode == "relative"
    return numbers[rank - 1] if rank <= len(numbers) else None


def rank_rows(meta, numbers, task):
    body = task["source"]
    assert digest(body) == meta["source_sha"]
    assert digest(task["question"]) == meta["question_sha"]
    assert meta["head"] == body[:7875].count("\n")
    assert meta["tail_first"] == 2 + body[:-7875].count("\n")
    source = body.split("\n")
    assert meta["last"] == len(source) - int(body.endswith("\n"))
    docs = {i: source[i - 1] for i in numbers if source[i - 1].strip()}
    assert len(docs) == meta["nonempty"]

    def split(s):
        parts = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s)
        return re.findall(r"[a-z0-9]{2,}", parts.lower())

    query = list(dict.fromkeys(split(task["question"])))
    counts = {i: Counter(split(text)) for i, text in docs.items()}
    frequencies = Counter(t for c in counts.values() for t in c)
    lengths = {i: sum(ct.values()) for i, ct in counts.items()}
    n = len(docs)
    avg = sum(lengths.values()) / n or 1
    scores = dict.fromkeys(docs, 0.0)
    for t in query:
        df = frequencies[t]
        scale = math.log(1 + (n - df + 0.5) / (df + 0.5)) * 2.2
        for i, tf in counts.items():
            if tf[t] > 0:
                adjust = 1.2 * (0.25 + 0.75 * lengths[i] / avg)
                scores[i] += scale * tf[t] / (tf[t] + adjust)
    ranking = sorted(docs, key=lambda i: (-scores[i], i))
    assert ranking[0] == meta["bm25"]
    return {i: docs[i] for i in ranking}


def check_word(word, ledger, displayed):
    x = word.strip()
    found = []
    if x.isidentifier():
        # A word must have a boundary on both sides, even for combining marks.
        def member(text):
            start = text.find(x)
            while start >= 0:
                end = start + len(x)
                if not re.search(r"\w$", text[:start]) and not re.match(
                    r"\w", text[end:]
                ):
                    return True
                start = text.find(x, start + 1)
            return False

        found = [i for i, s in displayed.items() if member(s)]
    assert ledger["name"] == x.isidentifier()
    assert ledger["number"] == x.isdecimal()
    assert ledger["positions"] == len(found)
    assert ledger["first"] == next(iter(found), None)


def compare(size, cases, local, workspace):
    primary = rows(ROOT / f"choices-{size}.jsonl")
    recovery = rows(ROOT / f"names-{size}.jsonl")
    raw = rows(workspace / f"raw-{size}.jsonl") if workspace else None
    if raw is not None:
        assert len(raw) == len(primary)
    seen = set()
    grouped = {mode: Counter() for mode in MODES}
    for j, (p, q) in enumerate(zip(primary, recovery, strict=True)):
        key, mode = p["key"], p["mode"]
        assert q["key"] == key and q["mode"] == mode
        assert p["answer_sha"] == q["answer_sha"]
        assert (key, mode) not in seen
        seen.add((key, mode))
        numbers, best, gold = cases[key]
        direct = target(p["answer"], numbers, mode)
        if raw is not None:
            answer = raw[j]["answer"]
            assert key == raw[j]["key"] and mode == raw[j]["mode"]
            assert digest(answer) == p["answer_sha"]
            assert direct == target(answer, numbers, mode)
            check_word(answer, q, local[key])
        named = q["first"]
        assert (named is None) == (q["positions"] == 0)
        if named is not None:
            assert named in numbers
        c = grouped[mode]
        origin = best in gold
        always = (direct or best) in gold
        enhanced = (direct or named or best) in gold
        c.update(
            valid=int(direct is not None),
            exact=int(direct in gold),
            best=int(origin),
            default=int(always),
            ranked=int(enhanced),
            gained=int(enhanced and not origin),
            lost=int(origin and not enhanced),
            word_used=int(not direct and named is not None),
            word_hits=int(not direct and named in gold),
            word_gains=int(enhanced and not always),
            word_losses=int(always and not enhanced),
        )
    assert len(seen) == 4 * len(cases) == 576
    released = json.loads((ROOT / f"fallback-{size}.json").read_text())["policy"]
    for mode, c in grouped.items():
        d = released["ranked"][mode]
        assert c["best"] == 22 and c["ranked"] == d["hits"]
        assert c["gained"] == d["gains_vs_lexical"]
        assert c["lost"] == d["losses_vs_lexical"]
        assert c["exact"] == released["strict"][mode]["hits"]
        assert c["default"] == released["default"][mode]["hits"]
        assert c["ranked"] - c["default"] == c["word_gains"] - c["word_losses"]
    return grouped


def main(folder=None):
    meta = json.loads((ROOT / "positions.json").read_text())
    answers = json.loads((ROOT / "membership.json").read_text())["files"]
    tasks = {t["key"]: t for t in rows(folder / "tasks.jsonl")} if folder else {}
    local, cases = {}, {}
    for t, a in zip(meta, answers, strict=True):
        key = t["key"]
        assert key == a["key"] and key not in cases
        numbers = [*range(1, t["head"] + 1), *range(t["tail_first"], t["last"] + 1)]
        assert set(a["visible"]) == set(a["changed"]).intersection(numbers)
        cases[key] = numbers, t["bm25"], set(a["visible"])
        if folder:
            local[key] = rank_rows(t, numbers, tasks[key])
    return {s: compare(s, cases, local, folder) for s in ("7", "4")}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path)
    if not __debug__:
        p.error("Enable assertions")
    print(json.dumps(main(p.parse_args().raw), sort_keys=True, indent=2))
