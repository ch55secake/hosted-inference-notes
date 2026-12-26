"""Optional source audit of binary grades. Retain only aggregate counts."""

import argparse
import json
import re
from collections import Counter

from collect import DESIGN, frozen
from sources import ARMS, FIELD, HERE, INDEX, check, extract, hf, ids, original, serialize, sha


def observe(blob, index, source=None):
    allowed = set(ids())
    observations = {}
    for line in blob.splitlines():
        tags = {k.decode(): v.decode() for k, v in FIELD.findall(line)}
        if tags.get("task") not in allowed or tags.get("arm") not in ARMS:
            continue
        s = source or tags.get("source")
        if s not in INDEX:
            continue
        r = json.loads(line)
        key = (s, r["task"], r["pair"], r["arm"])
        check(key in index and key not in observations, "unexpected cell")
        y, note = r["passed"], r.get("failed")
        if not source and note is not None:
            note = r["failed"] = json.loads(note)
        check(y in (0, 1) and r["of"] == 1, "grade changed")
        if y:
            check(not note, "unexpected failure flag on a pass")
        else:
            check(re.fullmatch(r"[1-9][0-9]* tests, first .+", note), "unknown failure encoding")
        observations[key] = r
    return observations


def summary(src, rows):
    grouped = {}
    for (s, task, r, arm), row in rows.items():
        check(s == src, "foreign source")
        grouped.setdefault((task, r), {})[arm] = row
    groups = [tuple(g[k] for k in ARMS) for g in grouped.values() if set(g) == set(ARMS)]
    both = [(a, b) for a, b in groups if not a["passed"] and not b["passed"]]
    pairs = Counter((x["passed"], y["passed"]) for x, y in groups)
    report = {
        "pairs": len(groups),
        "passed": sum(a["passed"] + b["passed"] for a, b in groups),
        "flagged": sum(bool(w.get("failed")) for g in groups for w in g),
        "both_fail": len(both),
        "same_failure_summary_among_both_fail": sum(a["failed"] == b["failed"] for a, b in both),
        "grade_pairs": [[pairs[x, y] for y in range(2)] for x in range(2)],
    }
    if src == "swe-builder.ndjson":
        check(len(groups) == len(ids()) == 75 and len(rows) == 150, "incomplete controls")
        report["distinct_fields"] = {
            k: sum(x[k] != y[k] for x, y in groups)
            for k in (
                "turns",
                "seconds",
                "output",
                "cacheRead",
                "cacheWrite",
                "tokens",
                "tools",
                "calls",
                "order",
                "shard",
            )
        }
        report["distinct_failure_summaries"] = len({r["failed"] for p in both for r in p})
        report["shard_count"] = len({r["shard"] for p in groups for r in p})
        amounts = [sum(x["calls"].values()) - sum(y["calls"].values()) for x, y in groups]
        report["lean_requests_lower_tied_higher"] = [
            sum(v > 0 for v in amounts),
            amounts.count(0),
            sum(v < 0 for v in amounts),
        ]
    return report


def audit():
    frozen()
    raw = hf()
    index = extract(raw)
    check(sha(serialize(index)) == DESIGN, "unexpected key projection")
    aggregate = observe(raw, index)
    results = {}
    for k in INDEX:
        input_file = original(k)
        check(
            extract(input_file, k) == {x: v for x, v in index.items() if x[0] == k}, "upstream keys"
        )
        rows = observe(input_file, index, k)
        for key, r in rows.items():
            check(aggregate[key].get("failed") == r.get("failed"), "failure field mismatch")
        results[k] = summary(k, rows)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", required=True, action="store_true")
    p.add_argument("--write", action="store_true")
    opt = p.parse_args()
    path = HERE / "audit.json"
    payload = json.dumps(audit(), sort_keys=True, indent=2) + "\n"
    if opt.write and not path.exists():
        path.write_text(payload)
    check(path.read_text() == payload, "grade audit changed")
    print("Original binary labels and failure metadata verified")
