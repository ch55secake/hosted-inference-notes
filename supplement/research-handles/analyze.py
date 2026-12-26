"""Offline pointer decisions and paired token accounting. No target text needed."""

import argparse
import json
import random
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median

from baselines import addresses
from decisions import read
from handles import HERE, MODES, digest, labels

SEED = 261227
DRAWS = 10_000
N = 144


def verified():
    for item in (HERE / "frozen.sha256").read_text().splitlines():
        sha, file = item.split()
        assert sha256((HERE / file).read_bytes()).hexdigest() == sha, file
    files = json.loads((HERE / "membership.json").read_text())["files"]
    positions = json.loads((HERE / "positions.json").read_text())
    assert (
        N
        == len(files)
        == len({f["repo"].lower() for f in files})
        == len({f["key"] for f in files})
    )
    assert (
        N
        == len({f["source_hash"] for f in files})
        == len({f["question_hash"] for f in files})
    )
    assert not {r["repo"].lower() for r in files} & {
        r["repo"].lower()
        for r in json.loads((HERE.parent / "research-address/files.json").read_text())[
            "files"
        ]
    }
    cases = {}
    for f, pos in zip(files, positions, strict=True):
        assert (f["key"], f["source_hash"], f["question_hash"]) == (
            pos["key"],
            pos["source_sha"],
            pos["question_sha"],
        )
        source = addresses(pos)
        gold = f["visible"]
        assert gold and set(gold) == set(source) & set(f["changed"])
        cases[f["key"]] = dict(pos, lines=source, gold=gold)
    return cases


def synthetic(cases):
    out = {}
    for k in ("first", "bm25", "bm25_neighbors"):
        differences = [min(abs(p[k] - v) for v in p["gold"]) for p in cases.values()]
        out[k] = {
            "hits": differences.count(0),
            "near": sum(d <= 3 for d in differences),
        }
    out.update(
        uniform_expected=sum(len(p["gold"]) / p["nonempty"] for p in cases.values()),
        gold=sum(len(p["gold"]) for p in cases.values()),
        rows=sum(len(p["lines"]) for p in cases.values()),
        head_only=sum(max(p["gold"]) <= p["head"] for p in cases.values()),
        tail_only=sum(min(p["gold"]) >= p["tail_first"] for p in cases.values()),
    )
    return out


def classify(label, case, mode):
    if label == "?":
        return "abstain", None
    if label is None:
        return "invalid", None
    names = labels(mode, case["lines"])
    if label not in names:
        return "absent", None
    addr = case["lines"][names.index(label)]
    return "address", addr


def score(r, case, relaxed):
    text = r["answer"]
    if text is not None:
        assert digest(text) == r["answer_sha"]
        label = read(text, relaxed)
    else:
        # A redacted free-text answer failed even the single-wrapper parser.
        assert r["unparsed"]
        label = None
    kind, addr = classify(label, case, r["mode"])
    hit = addr in case["gold"]
    near = addr is not None and min(abs(addr - v) for v in case["gold"]) <= 3
    group = (
        "head"
        if max(case["gold"]) <= case["head"]
        else ("tail" if min(case["gold"]) >= case["tail_first"] else "both")
    )
    return dict(
        kind=kind,
        addr=addr,
        hit=hit,
        near=near,
        group=group,
        **{k: r[k] for k in ("input", "output", "first_ms", "ms", "stop")},
    )


def ratio(total, successes):
    return total / successes if successes else None


def summarize(data):
    c = Counter(r["kind"] for r in data)
    hit = sum(r["hit"] for r in data)
    total = sum(r["input"] for r in data)
    seconds = round(sum(r["ms"] for r in data) / 1000, 4)
    subgroup = {}
    for name in ("head", "tail", "both"):
        selected = [r for r in data if r["group"] == name]
        subgroup[name] = {"n": len(selected), "hits": sum(r["hit"] for r in selected)}
    return {
        "n": len(data),
        "hits": hit,
        "near": sum(r["near"] for r in data),
        "types": c,
        "length_stops": sum(r["stop"] == "length" for r in data),
        "input": total,
        "output": sum(r["output"] for r in data),
        "input_per_hit": ratio(total, hit),
        "seconds": seconds,
        "seconds_per_hit": ratio(seconds, hit),
        "median_ms": median(r["ms"] for r in data),
        "first_ms": median(r["first_ms"] for r in data),
        "subgroup": subgroup,
    }


def paired(a, b):
    rows = [
        (
            x["input"],
            y["input"],
            x["hit"],
            y["hit"],
            x["near"],
            y["near"],
            x["ms"],
            y["ms"],
        )
        for x, y in zip(a, b, strict=True)
    ]

    def stats(sample):
        u, v, i, j, s, t, ma, mb = map(sum, zip(*sample))
        return (
            100 * (1 - u / v),
            100 * (i - j) / len(sample),
            100 * (1 - u * j / (v * i)) if i and j else None,
            100 * (s - t) / len(sample),
            100 * (1 - ma / mb),
        )

    c = Counter()
    for x, y in zip(a, b, strict=True):
        c["wins"] += x["hit"] and not y["hit"]
        c["losses"] += y["hit"] and not x["hit"]
        c["neither"] += not (x["hit"] or y["hit"])
        c["both"] += x["hit"] and y["hit"]
        c["same_address"] += x["addr"] is not None and x["addr"] == y["addr"]
        c["fewer_input"] += x["input"] < y["input"]
        c["faster"] += x["ms"] < y["ms"]
        c["more_input"] += x["input"] > y["input"]
    rng = random.Random(SEED)
    dist = [stats(rng.choices(rows, k=len(rows))) for _ in range(DRAWS)]
    out = dict(c)
    names = (
        "saved_input_pct",
        "change_hit_pp",
        "saved_input_per_hit_pct",
        "change_near_pp",
        "saved_time_pct",
    )
    for name, point, draws in zip(names, stats(rows), zip(*dist), strict=True):
        defined = sorted(v for v in draws if v is not None)
        interval = [defined[249], defined[9749]] if len(defined) == DRAWS else None
        out[name] = {
            "value": point,
            "ci95": interval,
            "undefined": DRAWS - len(defined),
        }
    ci = out["saved_input_per_hit_pct"]["ci95"]
    out["criterion"] = bool(ci and ci[0] > 0 and c["wins"] >= c["losses"])
    return out


def evaluate(path, size):
    cases = verified()
    expected = json.loads((HERE / f"prompts-{size}.json").read_text())
    actual = [json.loads(r) for r in path.read_text().splitlines()]
    assert len(expected) == len(actual) == len(cases) * 4
    by = defaultdict(dict)
    for r, p in zip(actual, expected, strict=True):
        k = r["key"]
        assert (k, r["mode"], r["prompt_sha"], r["input"]) == (
            p["key"],
            p["mode"],
            p["sha"],
            p["size"],
        )
        assert r["mode"] not in by[k] and r["mode"] in MODES
        assert r["stop"] in ("length", "stop") and 0 < r["output"] <= 16
        assert 0 <= r["first_ms"] <= r["ms"]
        by[k][r["mode"]] = r
    assert set(by) == set(cases)
    out = {"baselines": synthetic(cases), "size": size, "calls": len(actual)}
    for relaxed in (False, True):
        arms = {
            m: [score(by[k][m], c, relaxed) for k, c in cases.items()] for m in MODES
        }
        paired_modes = [
            ("dictionary", "absolute"),
            ("column", "absolute"),
            ("relative", "absolute"),
            ("dictionary", "column"),
            ("dictionary", "relative"),
        ]
        results = {
            "arms": {m: summarize(v) for m, v in arms.items()},
            "comparisons": {
                u + "-" + v: paired(arms[u], arms[v]) for u, v in paired_modes
            },
        }
        out["wrapped" if relaxed else "strict"] = results
    return out


def release(raw, destination):
    with destination.open("x") as f:
        for line in raw.read_text().splitlines():
            r = json.loads(line)
            answer = r["answer"]
            assert digest(answer) == r["answer_sha"]
            if read(answer, True) is None:
                r.update(unparsed=True, answer=None)
            print(json.dumps(r, separators=(",", ":")), file=f)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("size", choices=("7", "4"))
    p.add_argument("--release", type=Path)
    a = p.parse_args()
    path = HERE / f"choices-{a.size}.jsonl"
    if a.release:
        release(a.release, path)
    print(json.dumps(evaluate(path, a.size), indent=2))
