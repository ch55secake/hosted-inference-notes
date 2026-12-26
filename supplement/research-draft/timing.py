"""Score the local timing pairs without loading weights or archived programs."""

import argparse
import json
import random
from collections import Counter
from math import isfinite
from pathlib import Path
from statistics import median

from archive_score import verify
from benchmark import validate
from dialog import CAP, HERE, NAMES, sequence, token_digest

SEED = 261219
DRAWS = 10_000
TIMES = ("total_ns", "decode_ns", "prefill_ns")
PAIRS = (
    ("complete", "serial"),
    ("complete", "stock"),
    ("complete", "syntax"),
    ("syntax", "serial"),
    ("stock", "serial"),
)


def check_id(s):
    return (
        isinstance(s, str) and len(s) == 64 and all(c in "0123456789abcdef" for c in s)
    )


def public(meta, row):
    validate(row, row["method"], meta, row["threshold"])
    kept = row.copy()
    ids = kept.pop("ids")
    assert len(ids) == row["output"]
    assert all(type(i) is int and i >= 0 for i in ids)
    kept["syntax_output"] = token_digest(ids[: meta["syntax"]])
    return kept


def validate_public(meta, row, margin):
    assert isfinite(margin) and margin > 0 and row["method"] in NAMES
    assert type(row["stopped"]) is bool and type(row["output"]) is int
    assert row["key"] == meta["key"] and row["threshold"] == margin
    assert row["input"] == meta["input"] and row["prompt_sha"] == meta["prompt_sha"]
    assert 0 < row["output"] <= CAP and (row["output"] == CAP or row["stopped"])
    assert all(check_id(row[k]) for k in ("token_sha", "text_sha", "syntax_output"))
    assert all(type(row[t]) is int and row[t] > 0 for t in TIMES)
    assert row["total_ns"] == row["decode_ns"] + row["prefill_ns"]
    method = row["method"]
    info = row["block"]
    if method in ("complete", "syntax"):
        prefix = "draft" if method == "complete" else "syntax"
        assert info["length"] == meta[prefix]
        assert row["proposal_sha"] == meta[prefix + "_sha"]
        assert type(info["match"]) is bool and type(info["accepted"]) is bool
        assert type(info["prefix"]) is int and 0 <= info["prefix"] <= info["length"]
        assert info["match"] == (info["length"] == info["prefix"])
        assert isfinite(info["gap"]) and info["gap"] >= 0
        # Reconstruct independently of the online verifier.
        accepted = info["prefix"] == info["length"] and info["gap"] >= margin
        assert info["accepted"] == accepted
        if accepted:
            assert row["output"] > meta["syntax"]
            assert row["syntax_output"] == meta["syntax_sha"]
            if method == "complete":
                assert row["token_sha"] == meta["draft_sha"]
                assert row["stopped"] and row["output"] == meta["draft"]
    else:
        assert info is None and row["proposal_sha"] is None


def prepare(source, size, split, margin, release=False):
    inventory = json.loads((HERE / "contexts.json").read_text())
    folder = HERE
    if split == "test":
        from forms import FINAL, check

        check()
        folder = FINAL
    packets = json.loads((folder / "preflight.json").read_text())[size][split]
    assert [r["key"] for r in packets] == [r["key"] for r in inventory[split]["items"]]
    assert all(v["prefix_matches"] for v in packets)
    for field in ("content", "key", "repo"):
        ids = [v[field] for part in inventory.values() for v in part["items"]]
        assert len(ids) == len(set(ids)) == 216
    if split == "test" and size == "4":
        from allocation import prefix, read

        packets = prefix(packets, read())
        assert packets, "No 4B transfer allocated"
    raw = list(map(json.loads, Path(source).read_text().splitlines()))
    public_rows = []
    result = {m["key"]: {} for m in packets}
    for (meta, method), record in zip(sequence(packets), raw, strict=True):
        assert record["method"] == method
        if release:
            record = public(meta, record)
        validate_public(meta, record, margin)
        assert method not in result[record["key"]]
        result[record["key"]][method] = record
        public_rows.append(record)
    assert all(set(case) == set(NAMES) for case in result.values())
    return [result[k] for k in sorted(result)], public_rows


def equal(a, b):
    return all(a[k] == b[k] for k in ("output", "stopped", "text_sha", "token_sha"))


def arm(cases, method):
    rows = [case[method] for case in cases]
    out = {
        "n": len(rows),
        "tokens": sum(r["output"] for r in rows),
        "input": sum(r["input"] for r in rows),
        "stopped": sum(r["stopped"] for r in rows),
        "vs_serial": sum(
            equal(r, c["serial"]) for r, c in zip(rows, cases, strict=True)
        ),
        "vs_stock": sum(equal(r, c["stock"]) for r, c in zip(rows, cases, strict=True)),
        "totals_ms": {k: sum(r[k] for r in rows) / 1e6 for k in TIMES},
        "medians_ms": {k: median(r[k] for r in rows) / 1e6 for k in TIMES},
        "terminals": sum(
            r["token_sha"] == c["complete"]["proposal_sha"]
            for r, c in zip(rows, cases, strict=True)
        ),
        "prefixes": sum(
            r["syntax_output"] == c["syntax"]["proposal_sha"]
            for r, c in zip(rows, cases, strict=True)
        ),
    }
    if method in ("syntax", "complete"):
        report = Counter()
        for r, c in zip(rows, cases, strict=True):
            b = r["block"]
            kind = (
                "accepted"
                if b["accepted"]
                else ("low_margin" if b["match"] else "mismatch")
            )
            report[kind] += 1
            report[kind + "_changes"] += not equal(r, c["serial"])
        out["block"] = report
        conditional = {}
        for state in (True, False):
            subset = [c for c in cases if c[method]["block"]["accepted"] == state]
            if not subset:
                continue
            conditional["accepted" if state else "fallback"] = {
                "n": len(subset),
                "total_ms": sum(c[method]["total_ns"] for c in subset) / 1e6,
                "serial_ms": sum(c["serial"]["total_ns"] for c in subset) / 1e6,
            }
        out["conditional"] = conditional
    return out


def time_pairs(cases):
    # One vector per repository. The same sampled indices drive all contrasts.
    paired = {}
    index = {
        (m, k): i for i, (m, k) in enumerate((m, k) for m in NAMES for k in TIMES[:2])
    }
    costs = [tuple(c[m][t] for m, t in index) for c in cases]
    draws = {pair: {k: [] for k in TIMES[:2]} for pair in PAIRS}
    rng = random.Random(SEED)
    for _ in range(DRAWS):
        sums = tuple(map(sum, zip(*rng.choices(costs, k=len(costs)), strict=True)))
        for p, q in PAIRS:
            for k in TIMES[:2]:
                draws[p, q][k].append(100 * (1 - sums[index[p, k]] / sums[index[q, k]]))
    for p, q in PAIRS:
        scores = {}
        for k in TIMES[:2]:
            a = [c[p][k] for c in cases]
            b = [c[q][k] for c in cases]
            vals = sorted(draws[p, q][k])
            scores[k] = {
                "saved_pct": 100 * (1 - sum(a) / sum(b)),
                "speedup": sum(b) / sum(a),
                "faster": sum(x < y for x, y in zip(a, b, strict=True)),
                "ci95_pct": [vals[249], vals[9749]],
                "median_change_ms": median(
                    (y - x) / 1e6 for x, y in zip(a, b, strict=True)
                ),
            }
        scores["equal"] = sum(equal(c[p], c[q]) for c in cases)
        paired[p + "-vs-" + q] = scores
    return paired


def score(cases, margin):
    total = time_pairs(cases)
    ref = total["complete-vs-serial"]
    return {
        "contexts": len(cases),
        "threshold": margin,
        "arms": {k: arm(cases, k) for k in NAMES},
        "paired": total,
        "token_disagreements": {
            k: [v[k]["key"] for v in cases if not equal(v[k], v["serial"])]
            for k in NAMES
        },
        "favorable": ref["total_ns"]["ci95_pct"][0] > 0 and ref["equal"] == len(cases),
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("split", choices=("dev", "test"))
    p.add_argument("size", choices=("7", "4"))
    p.add_argument("--margin", type=float, default=1.0)
    p.add_argument("--release", type=Path)
    args = p.parse_args()
    verify("pilot.sha256" if args.split == "dev" else "live.sha256")
    dest = HERE / f"actions-{args.split}-{args.size}.jsonl"
    cases, records = prepare(
        args.release or dest, args.size, args.split, args.margin, bool(args.release)
    )
    report = score(cases, args.margin)
    if args.release:
        with dest.open("x") as f:
            for r in records:
                print(json.dumps(r, sort_keys=True, separators=(",", ":")), file=f)
    print(json.dumps(report, indent=2, sort_keys=True))
