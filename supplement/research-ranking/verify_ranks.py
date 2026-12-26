"""Offline ranking audit and publication of prompt-free numeric records."""

import argparse
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from views import ROOT, WORDS, digest, fill, membership, order, parse, subset, top


def inputs():
    for entry in (ROOT / "frozen.sha256").read_text().splitlines():
        h, file = entry.split()
        assert sha256((ROOT / file).read_bytes()).hexdigest() == h, file
    x = json.loads((ROOT / "preflight.json").read_text())
    tokens = x["tokens"]
    assert list(tokens) == WORDS and len(set(tokens.values())) == len(WORDS)
    meta = membership()
    assert len(x["cases"]) == len({r["key"] for r in x["cases"]}) == 201
    for case in x["cases"]:
        k = case["key"]
        assert meta[k][0] == case["cohort"]
        full = case["full"]
        assert full == sorted(set(full)) and len(full) == len(set(case["tags"]))
        assert all(n in full for n in meta[k][1]["visible"])
        assert len(set(case["best"])) == 24 and set(case["best"]) <= set(full)
        assert case["short"] == subset(full, case["best"])
        assert all(len(case[k]) >= 5 for k in ("full", "short"))
        assert list(case["arms"]) == order(k)
    return tokens, x["cases"], meta


def trimmed(r, names):
    """Keep replies made solely of labels and separators. Other text stays private."""
    raw = r.pop("answer")
    assert digest(raw) == r["answer_sha"]
    clean = re.fullmatch(r"[A-Z\s,.*;:?!\(\)\[\]'0-9_`-]*", raw)
    # Avoid publishing arbitrary content from the file or issue.
    words = re.findall(r"[A-Z]+", raw)
    if clean and all(s in names for s in words) and len(raw) <= 120:
        r["answer"] = raw
    if r["mode"].endswith("list"):
        chosen, valid = parse(raw, names)
        assert r["strict"] == valid
        r["labels"] = [names[i] for i in chosen]
    return r


def verify_cell(case, mode, record, vocab, publish=False):
    r = dict(record)
    side, policy = mode.split("-")
    assert (r["key"], r["mode"]) == (case["key"], mode)
    assert all(r[key] == value for key, value in case["arms"][mode].items())
    assert r["stop"] in ("length", "stop")
    limit = 1 if policy == "scores" else 32
    assert 0 < r["output"] <= limit
    assert r["stop"] != "length" or r["output"] == limit
    assert r["ms"] >= r["generation_ms"] > 0
    numbers = case[side]
    tags = dict(zip(case["full"], case["tags"], strict=True))
    names = [tags[n] for n in numbers]
    ids = [vocab[t] for t in names]
    index = dict(zip(ids, numbers, strict=True))
    assert len(r["values"]) == len(ids)
    scores = [numbers[i] for i in top(r["values"], ids)]
    assert len(set(r["lexicon"])) == len(r["lexicon"]) == 20
    limited = [index[i] for i in r["lexicon"] if i in index][:5]
    assert limited == scores[: len(limited)]
    if publish:
        r = trimmed(r, names)
    assert len(bytes.fromhex(r["answer_sha"])) == 32
    if "answer" in r:
        assert digest(r["answer"]) == r["answer_sha"]
    if policy == "list":
        if "answer" in r:
            parsed, valid = parse(r["answer"], names)
            assert [names[i] for i in parsed] == r["labels"] and valid == r["strict"]
        expected = [numbers[names.index(s)] for s in r["labels"]]
        assert len(set(expected)) == len(expected) <= 5
        assert not r["strict"] or len(expected) == 5
    else:
        assert r["strict"] is None
        expected = scores
    assert r["picked"] == expected
    assert set(expected) <= set(numbers)
    predictions = {
        "chosen": expected,
        "filled": fill(expected, case["best"]),
        "first": scores,
        "top20": limited,
        "top20_fill": fill(limited, case["best"]),
    }
    if policy == "list":
        predictions["strict"] = expected if r["strict"] else []
    facts = {
        "valid_first": r["first"] in index,
        "top20_full": len(limited) == 5,
        "strict_list": bool(r["strict"]),
        "five": len(expected) == 5,
        "empty": len(expected) == 0,
        "saved_text": "answer" in r,
        "length": r["stop"] == "length",
    }
    return r, predictions, facts


def packet(path, publish=False):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    tokens, cases, catalog = inputs()
    data = [json.loads(s) for s in path.read_bytes().splitlines()]
    assert len(data) == 804
    released = []
    checks = []
    for case in cases:
        key = case["key"]
        part, meta = catalog[key]
        truth = set(meta["visible"])
        record = {
            "key": key,
            "part": part,
            "gold": truth,
            "retained": len(truth & set(case["short"])),
            "lexical": case["best"][:5],
            "arms": {},
        }
        for mode in order(key):
            cell = data[len(released)]
            r, predictions, flags = verify_cell(case, mode, cell, tokens, publish)
            released.append(r)
            record["arms"][mode] = {
                "input": r["input"],
                "output": r["output"],
                "ms": r["ms"],
                "predictions": predictions,
                "flags": flags,
            }
        checks.append(record)
    return checks, released


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--write", type=Path)
    args = p.parse_args()
    decisions, out = packet(args.file, bool(args.write))
    if args.write:
        with args.write.open("x") as dest:
            for row in out:
                print(
                    json.dumps(row, separators=(",", ":"), allow_nan=False), file=dest
                )
        assert decisions == packet(args.write)[0]
    print(len(out), "requests,", len(decisions), "issues")
    print("Replies included", Counter("answer" in r for r in out))
