"""Offline, paired analysis using only the numeric ledgers in this directory."""

import json
import random
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from statistics import median

from experiment import rows

HERE = Path(__file__).resolve().parent
DIRECT = (
    "range",
    "syntax",
    "indent",
    "one",
    "two",
    "four",
    "placed",
    "search",
    "rewrite",
)
CONTROL = (
    "source",
    "source-first",
    "after-source",
    "after-rewrite",
    "unique-source",
    "unique-rewrite",
    "range-then-rewrite",
    "placed-then-rewrite",
    "search-then-rewrite",
    "rewrite-then-search",
)
RETRIES = ("retry", "source-retry", "rewrite-retry", "source1-retry", "rewrite1-retry")
PAIRS = [
    ("placed", "range"),
    ("placed", "indent"),
    ("placed", "one"),
    ("placed", "search"),
    ("placed", "rewrite"),
    ("placed-then-rewrite", "range-then-rewrite"),
    ("placed-then-rewrite", "search-then-rewrite"),
    ("after-rewrite", "rewrite"),
    ("after-source", "rewrite"),
    ("after-rewrite", "after-source"),
    ("unique-rewrite", "rewrite"),
    ("source-first", "rewrite"),
    ("after-rewrite", "rewrite-then-search"),
    ("rewrite-retry", "retry"),
    ("source-retry", "retry"),
    ("rewrite1-retry", "retry"),
    ("source1-retry", "retry"),
    ("after-rewrite", "retry"),
    ("rewrite-retry", "source-retry"),
]
DRAWS = 10_000


def joint(m):
    return bool(m["green"] and m["blind"] and m["pack"])


@dataclass(frozen=True)
class Result:
    green: bool
    good: bool
    calls: int
    inp: int
    out: int
    generation: float

    @property
    def units(self):
        return self.inp + 4 * self.out


def path(r, policy):
    """Pick by visible checks, then grade only the chosen candidate."""
    m = r["meta"]
    direct = {k: ("range" if k not in ("rewrite", "search", "retry") else k) for k in m}

    def candidate(name):
        if name.startswith("@"):
            key = name[1:].rstrip("1")
            v = r["local"][key]
            eligible = v["n"] == 1 if name.endswith("1") else v["n"] > 0
            return dict(v, green=eligible), None
        return m[name], direct[name]

    if policy in DIRECT:
        seq = [policy]
    elif policy in (
        "range-then-rewrite",
        "placed-then-rewrite",
        "search-then-rewrite",
        "rewrite-then-search",
    ):
        seq = policy.split("-then-")
    elif policy == "source":
        seq = ["@source"]
    elif policy == "source-first":
        seq = ["@source", "rewrite"]
    elif policy.startswith(("after-", "unique-")):
        prefix, which = policy.split("-")
        seq = ["rewrite", "@" + which + ("1" if prefix == "unique" else "")]
    elif policy == "retry":
        seq = ["rewrite", "retry"]
    elif policy.endswith("-retry"):
        seq = ["rewrite", "@" + policy.split("-")[0], "retry"]
    else:
        raise KeyError(policy)
    spent = []
    for k in seq:
        current, method = candidate(k)
        if method:
            spent.append(r["calls"][method])
        if current["green"]:
            break
    return Result(
        bool(current["green"]),
        joint(current),
        len(spent),
        sum(a["input"] for a in spent),
        sum(a["output"] for a in spent),
        sum(a["ms"] for a in spent),
    )


def ratio(a, b):
    return a / b if b else None


def summary(results):
    n = len(results)
    g = sum(x.green for x in results)
    p = sum(x.good for x in results)
    c = sum(x.calls for x in results)
    inputs = sum(x.inp for x in results)
    outputs = sum(x.out for x in results)
    return {
        "starts": n,
        "green": g,
        "solved": p,
        "false_green": g - p,
        "calls": c,
        "input": inputs,
        "output": outputs,
        "model_seconds": round(sum(x.generation for x in results) / 1000, 3),
        "calls_per_solve": ratio(c, p) if c else None,
        "input4_per_solve": ratio(inputs + 4 * outputs, p) if c else None,
        "precision": ratio(p, g),
        "rate": ratio(p, n),
    }


def estimates(z):
    n, sa, sb, ca, cb, fa, fb, ua, ub = z
    return [
        100 * (sa - sb) / n,
        100 * (fa - fb) / n,
        100 * (1 - ca * sb / (cb * sa)) if sa and sb and ca and cb else None,
        100 * (1 - ua * sb / (ub * sa)) if sa and sb and ua and ub else None,
    ]


def interval(p):
    s = sorted(v for v in p if v is not None)
    if len(s) != DRAWS:
        return None
    return [s[249], s[9749]]


def comparison(group, a, b):
    g = defaultdict(lambda: [0] * 9)
    pos = neg = 0
    for k, u, v in zip(group, a, b, strict=True):
        pos += int(u.good and not v.good)
        neg += int(v.good and not u.good)
        row = (
            1,
            u.good,
            v.good,
            u.calls,
            v.calls,
            u.green - u.good,
            v.green - v.good,
            u.units,
            v.units,
        )
        g[k] = [x + y for x, y in zip(g[k], row)]
    data = list(g.values())

    def stat(sample):
        return estimates(list(map(sum, zip(*sample))))

    base = stat(data)
    rnd = random.Random(261226)
    boot = [stat(rnd.choices(data, k=len(data))) for _ in range(DRAWS)]
    out = {
        "wins": pos,
        "losses": neg,
        "groups_won": sum(x[1] > x[2] for x in data),
        "groups_lost": sum(x[1] < x[2] for x in data),
    }
    for k, v, batch in zip(
        (
            "solve_change_pp",
            "false_change_pp",
            "calls_per_solve_saved_pct",
            "input4_per_solve_saved_pct",
        ),
        base,
        zip(*boot),
        strict=True,
    ):
        out[k] = {"value": v, "ci95": interval(batch), "undefined": batch.count(None)}
    return out


def profile(data):
    return {
        "n": len(data),
        "total": round(sum(data), 4),
        "median": median(data),
        "maximum": max(data),
        "p95": sorted(data)[(95 * len(data) + 99) // 100 - 1],
    }


def skipped(data, local, unique):
    """Cross-tabulate every avoided retry against what its real answer achieved."""
    cross = Counter()
    for r in data:
        if r["meta"]["rewrite"]["green"]:
            continue
        m = r["local"][local]
        if not m["n"] or (unique and m["n"] != 1):
            continue
        a = "solve" if m["blind"] and m["pack"] else "false"
        b = (
            "solve"
            if joint(r["meta"]["retry"])
            else ("false" if r["meta"]["retry"]["green"] else "fail")
        )
        cross[a + "-vs-" + b] += 1
    return dict(cross)


def measure(part, data):
    test = part != "dev"
    inventory = json.loads((HERE / "membership.json").read_text())[part]["items"]
    assert len(data) == len(inventory)
    assert len(data) == len({d["id"] for d in data})
    groups = [r["group"] for r in data]
    for row, item in zip(data, inventory, strict=True):
        assert (row["id"], row["group"], row["lines"]) == tuple(item[:3])
        m = row["meta"]
        assert set(row["calls"]) == (
            {"range", "search", "rewrite", "retry"}
            if test and not m["rewrite"]["green"]
            else {"range", "search", "rewrite"}
        )
        assert all(
            a["cap"] == 512 and 0 < a["output"] <= 512 for a in row["calls"].values()
        )
        assert (
            m["range"]["green"]
            <= m["indent"]["green"]
            <= m["one"]["green"]
            <= m["two"]["green"]
            <= m["placed"]["green"]
        )
        if m["range"]["green"]:
            assert not row["search"]["n"]
        assert row["search"]["runs"] <= row["search"]["n"] <= 32
        for k in ("placed", "indent", "one", "two", "four", "syntax"):
            if m["range"]["green"] or (k != "syntax" and not m[k]["green"]):
                assert m[k]["sha"] == m["range"]["sha"]
            if k != "syntax" and m[k]["green"]:
                assert m[k]["sha"] == m["placed"]["sha"]
        for key, v in row["local"].items():
            assert v["n"] == len(v["labels"]) and bool(v["n"]) == bool(v["sha"])
            assert (v.get("examined") or 0) <= 192
            if key == "rewrite" and m["rewrite"]["green"] or not row["examples"]:
                assert not v["n"]
    results = {
        k: [path(r, k) for r in data]
        for k in DIRECT + CONTROL + (RETRIES if test else ())
    }
    counts = {k: summary(v) for k, v in results.items()}
    paired = {
        a + " vs " + b: comparison(groups, results[a], results[b])
        for a, b in PAIRS
        if a in results and b in results
    }
    ref = [r["fixed"] for r in data]
    accepted = [i for i, r in enumerate(ref) if joint(r)]
    calibration = {
        k: sum(bool(r[k]) for r in ref)
        for k in ("valid", "green", "blind", "pack", "timed_out")
    }
    calibration.update(
        joint=len(accepted),
        conditional={k: summary([v[i] for i in accepted]) for k, v in results.items()},
    )
    stats = {
        "starts": len(data),
        "groups": len(set(groups)),
        "model_calls": sum(len(r["calls"]) for r in data),
        "no_examples": sum(not r["examples"] for r in data),
        "audit_inputs": sum(r["blind_n"] for r in data),
        "lines": profile([r["lines"] for r in data]),
        "policies": counts,
        "paired": paired,
        "reference": calibration,
    }
    costs = {}
    for k in ("range", "search", "rewrite", "retry"):
        items = [r for r in data if k in r["calls"]]
        if not items:
            continue
        a = [r["calls"][k] for r in items]
        costs[k] = dict(
            calls=len(items),
            valid=sum(r["meta"][k]["valid"] for r in items),
            checks_timed_out=sum(r["meta"][k]["timed_out"] for r in items),
            stops=dict(Counter(c["stop"] for c in a)),
            **{
                j: profile([c[j] for c in a])
                for j in ("ms", "first_ms", "output", "input")
            },
        )
    stats["generation"] = costs
    fixes = Counter()
    for r in data:
        m = r["meta"]["placed"]
        raw = r["meta"]["range"]
        if not raw["green"] and m["green"]:
            bucket = (
                "indent_only"
                if not m["shift"]
                else ("moved_and_indented" if m["indent"] else "moved")
            )
            fixes[bucket + "_green"] += 1
            fixes[bucket + "_joint"] += joint(m)
            fixes["was_valid_and_joint"] += bool(raw["valid"] and joint(m))
    stats["placement"] = dict(
        **{
            k: profile([r["search"][k] for r in data])
            for k in (
                "runs",
                "n",
                "extra_ms",
                "first4_ms",
                "selection_timeouts",
                "near1",
                "near2",
            )
        },
        parsed=sum(r["search"]["parse_ok"] for r in data),
        fixes=fixes,
        activated=sum(r["search"]["extra_ms"] > 0 for r in data),
        audit_timeouts=sum(r["meta"]["placed"]["timed_out"] for r in data),
    )
    for k in ("source", "rewrite"):
        subset = [
            r["local"][k]
            for r in data
            if (not r["meta"]["rewrite"]["green"] or k == "source")
        ]
        active = [r["local"][k] for r in data if not r["meta"]["rewrite"]["green"]]
        stats["tree_" + k] = dict(
            **{
                a: profile([d.get(a, 0) for d in subset])
                for a in ("ms", "wall_ms", "runs", "examined", "n", "timeouts")
            },
            failed_first_ms=profile([d["ms"] for d in active]),
            failed_first_trials=sum(d.get("examined", 0) for d in active),
            failed_first_runs=sum(d.get("runs", 0) for d in active),
            aborted=sum(d.get("aborted", 0) for d in subset),
            audit_timeouts=sum(d["timed_out"] for d in subset),
            multiple=sum(d["n"] > 1 for d in subset),
        )
        if test:
            stats["tree_" + k].update(
                vs_retry=skipped(data, k, False), unique_vs_retry=skipped(data, k, True)
            )
    return stats


def checks():
    for line in (HERE / "frozen.sha256").read_text().splitlines():
        digest, file = line.split()
        assert sha256((HERE / file).read_bytes()).hexdigest() == digest, file


if __name__ == "__main__":
    checks()
    for part in sys.argv[1:] or ("dev", "test", "he"):
        name = "pilot" if part == "dev" else part
        out = measure(part, rows(HERE / (name + ".jsonl")))
        print(json.dumps(out, indent=2))
