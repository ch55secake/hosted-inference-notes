"""Explore names returned to a label-copying question. All actions are read-only."""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from analyze import classify, verified
from decisions import read
from handles import HERE, MODES, digest

sys.path.insert(0, str(HERE.parent / "research-ranking"))
from views import lexical, visible


def rows(path):
    return list(map(json.loads, path.read_text().splitlines()))


def identify(answer, displayed, ranking):
    word = answer.strip()
    numeric = word.isdecimal()
    name = word.isidentifier()
    if name:
        exact = re.compile(r"(?<!\w)" + re.escape(word) + r"(?!\w)")
        hits = [n for n in ranking if exact.search(displayed[n])]
    else:
        hits = []
    return {
        "number": numeric,
        "name": name,
        "underscore": name and "_" in word,
        "positions": len(hits),
        "first": hits[0] if hits else None,
    }


def suggest(addr, first, matches, best):
    assert (matches == 0) == (first is None)
    return {
        "strict": addr,
        "unique": addr or (first if matches == 1 else None),
        "default": addr or best,
        "ranked": addr or first or best,
        "lexical": best,
    }


def extend(folder, size):
    tasks = rows(folder / "tasks.jsonl")
    meta = json.loads((HERE / "positions.json").read_text())
    local = {}
    for t, m in zip(tasks, meta, strict=True):
        assert t["key"] == m["key"]
        assert digest(t["source"]) == m["source_sha"]
        assert digest(t["question"]) == m["question_sha"]
        displayed, _ = visible(t)
        order = lexical(t["question"], displayed)
        assert order[0] == m["bm25"] and len(order) == m["nonempty"]
        local[t["key"]] = (displayed, order)
    result = []
    for r in rows(folder / ("raw-" + size + ".jsonl")):
        assert r["answer_sha"] == digest(r["answer"])
        entry = {k: r[k] for k in ("key", "mode", "answer_sha")}
        entry.update(identify(r["answer"], *local[r["key"]]))
        result.append(entry)
    return result


def audit(entries, size):
    cases = verified()
    choices = rows(HERE / ("choices-" + size + ".jsonl"))
    seen = set()
    full = {m: Counter() for m in MODES}
    methods = {
        k: {m: Counter() for m in MODES}
        for k in ("strict", "unique", "default", "ranked", "lexical")
    }
    for rec, item in zip(choices, entries, strict=True):
        assert set(item) == {
            "key",
            "mode",
            "answer_sha",
            "number",
            "name",
            "underscore",
            "positions",
            "first",
        }
        assert all(rec[k] == item[k] for k in ("key", "mode", "answer_sha"))
        k, mode = rec["key"], rec["mode"]
        assert (k, mode) not in seen
        seen.add((k, mode))
        c = cases[k]
        for label in ("name", "number", "underscore"):
            assert type(item[label]) is bool
            full[mode][label] += item[label]
        assert not (item["name"] and item["number"])
        assert not item["underscore"] or item["name"]
        if rec["answer"] is not None:
            text = rec["answer"].strip()
            assert digest(rec["answer"]) == rec["answer_sha"]
            assert (item["name"], item["number"]) == (
                text.isidentifier(),
                text.isdecimal(),
            )
            label = read(text)
        else:
            assert rec["unparsed"]
            label = None
        _, addr = classify(label, c, mode)
        n = item["positions"]
        assert type(n) is int and 0 <= n <= c["nonempty"]
        assert n == 0 or (item["name"] and item["first"] in c["lines"])
        ref = c["bm25"] in c["gold"]
        full[mode]["invalid_name"] += addr is None and item["name"]
        full[mode]["invalid_present"] += addr is None and n > 0
        guesses = suggest(addr, item["first"], n, c["bm25"])
        for policy, x in guesses.items():
            good = x in c["gold"]
            methods[policy][mode].update(
                returned=int(x is not None),
                hits=int(good),
                gains_vs_lexical=int(good and not ref),
                losses_vs_lexical=int(ref and not good),
            )
    assert len(seen) == 4 * len(cases)
    for mode in MODES:
        assert methods["lexical"][mode]["hits"] == 22
        assert (
            methods["strict"][mode]["hits"]
            == json.loads((HERE / f"results-{size}.json").read_text())["strict"][
                "arms"
            ][mode]["hits"]
        )
    return {"counts": full, "policy": methods}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("size", choices=("7", "4"))
    p.add_argument("--release", type=Path)
    args = p.parse_args()
    path = HERE / f"names-{args.size}.jsonl"
    if args.release:
        added = extend(args.release, args.size)
        audit(added, args.size)
        with path.open("x") as f:
            for entry in added:
                print(json.dumps(entry, separators=(",", ":")), file=f)
    print(json.dumps(audit(rows(path), args.size), sort_keys=True, indent=2))
