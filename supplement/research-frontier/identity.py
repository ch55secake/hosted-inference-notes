"""Audit recorded model names independently of requested settings.

Rebuild text-free rows from public ATIF files or inspect the shipped observations
without opening a single tool argument or program. Python 3.11+, no dependencies.
"""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

HOME = Path(__file__).resolve().parent
SOURCE = HOME.parent / "research-claude-bench"
SYSTEMS = {
    "S": "claude-sonnet-5-6",
    "O": "claude-opus-5-6",
    "A": "gpt-6.3-astra",
}
CATEGORIES = ("absent", "version", "unknown", "consistent", "other", "mixed")


def lines(p):
    return list(map(json.loads, p.read_bytes().splitlines()))


def tags(split):
    return (HOME / f"{split}.txt").read_text().splitlines()


def sha(s):
    return sha256(s.encode("utf-8")).hexdigest()


def ledger(split):
    task_set = tags("tasks")
    order = sorted(task_set, key=lambda t: sha("frontier-261226/" + t))
    assert order[:11] == tags("dev") and order[11:] == tags("test")
    assert len(order) == len(set(order)) == 51
    keys = tags(split)
    grades = lines(SOURCE / f"{split}.jsonl")
    assert len(grades) == len({r["id"] for r in grades}) == len(keys) * 15
    visits = {}
    for r in grades:
        assert r["task_name"] in keys and r["split"] == split
        assert type(r["reward"]) is int and r["reward"] in (0, 1)
        assert r["reasoning_effort"] == "max"
        assert r["model_name"] in SYSTEMS.values()
        visits.setdefault((r["task_name"], r["model_name"]), []).append(r)
    assert len(visits) == 3 * len(keys)
    for group in visits.values():
        assert len(group) == 5
        for i, r in enumerate(sorted(group, key=lambda v: sha(v["id"]))):
            assert r["trial_rank"] == i
    return grades


def norm(name, provider):
    return (name or "").removeprefix(provider + "/")


def project(data, row):
    # Only collect structural evidence. Keep session identifiers hashed.
    d = json.loads(data)
    agent = d["agent"]
    assert d["schema_version"].startswith("ATIF-") or d["schema_version"].startswith(
        "1."
    )
    assert d.get("session_id")
    counts = Counter()
    for step in d["steps"]:
        if step["source"] == "agent":
            counts[step.get("model_name") or ""] += 1
    return {
        "id": row["id"],
        "sha256": sha256(data).hexdigest(),
        "session_digest": sha(str(d["session_id"])),
        "schema": d["schema_version"],
        "agent": agent.get("name"),
        "version": agent.get("version"),
        "header": agent.get("model_name"),
        "names": dict(counts),
    }


def category(r, a):
    assert r["id"] == a["id"]
    if not a.get("sha256"):
        return "absent"
    if (r["agent_name"], r["agent_version"]) != (a["agent"], a["version"]):
        return "version"
    provider = r["model_provider"]
    root = norm(a.get("header"), provider)
    labels = {norm(k, provider) for k in a["names"] if k}
    if not root or not labels:
        return "unknown"
    if labels == {root}:
        return "consistent" if root == r["model_name"] else "other"
    return "mixed"


def matched(r, a):
    return (
        bool(a.get("sha256"))
        and (r["agent_name"], r["agent_version"]) == (a["agent"], a["version"])
        and norm(a.get("header"), r["model_provider"]) == r["model_name"]
    )


def read_ids(split):
    rows = ledger(split)
    obs = lines(HOME / f"identity-{split}.jsonl")
    assert [r["id"] for r in rows] == [a["id"] for a in obs]
    return list(zip(rows, obs, strict=True))


def describe(pairs):
    report = {}
    for code, system in SYSTEMS.items():
        items = [(r, a) for r, a in pairs if r["model_name"] == system]
        n = len(items)
        assert n
        by_task = Counter({r["task_name"]: 0 for r, _ in items})
        classes = Counter(dict.fromkeys(CATEGORIES, 0))
        headers = Counter()
        patterns = Counter()
        named = Counter()
        complete = 0
        for r, a in items:
            cat = category(r, a)
            classes[cat] += 1
            if cat == "consistent":
                by_task[r["task_name"]] += 1
                complete += int("" not in a["names"])
            headers[a.get("header") or "?"] += 1
            counts = a.get("names", {})
            named.update(counts)
            patterns[(a.get("header") or "?") + " | " + " ".join(sorted(counts))] += 1
        report[code] = {
            "trials": n,
            "classification": dict(classes),
            "without_unnamed": complete,
            "matching_header": sum(matched(r, a) for r, a in items),
            "consistent_trials_per_task": {
                str(i): list(by_task.values()).count(i) for i in range(6)
            },
            "headers": dict(headers),
            "steps": dict(named),
            "patterns": dict(patterns),
        }
    report["checks"] = {}
    for k in ("session_digest", "sha256"):
        xs = [a[k] for r, a in pairs if a.get(k)]
        report["checks"]["duplicate_" + k] = len(xs) - len(set(xs))
    return report


def collect(root, split):
    out = []
    for r in ledger(split):
        p = root / "atif" / split / r["model_name"] / (r["id"] + ".json")
        if not p.is_file():
            out.append({"id": r["id"]})
            continue
        try:
            a = project(p.read_bytes(), r)
        except (json.JSONDecodeError, KeyError, UnicodeDecodeError):
            a = {"id": r["id"]}
        out.append(a)
    return "".join(
        json.dumps(v, sort_keys=True, separators=(",", ":")) + "\n" for v in out
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", type=Path)
    ap.add_argument("--split", choices=("dev", "test"))
    args = ap.parse_args()
    if not __debug__:
        ap.error("Enable assertions")
    if args.raw:
        if not args.split:
            ap.error("Supply --split with --raw")
        print(collect(args.raw, args.split), end="")
    else:
        parts = {
            s: read_ids(s) for s in ([args.split] if args.split else ["dev", "test"])
        }
        if len(parts) > 1:
            parts["all"] = parts["dev"] + parts["test"]
        print(
            json.dumps(
                {s: describe(p) for s, p in parts.items()}, indent=2, sort_keys=True
            )
        )
