"""Independent exact-rational replay, coupling bounds and post hoc comparisons."""

import argparse
import json
import math
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "research-claude-bench"
NAMES = {"claude-sonnet-5-6": "S", "claude-opus-5-6": "O", "gpt-6.3-astra": "A"}
METRICS = ("attempts", "spend", "calls", "execution", "whole", "output")


def read(p):
    vs = list(map(json.loads, p.read_bytes().splitlines()))
    by_id = {v["id"]: v for v in vs}
    assert len(vs) == len(by_id)
    return by_id


def average(xs):
    items = list(xs)
    return F(sum(items), len(items)) if items and None not in items else None


def sample(split):
    parts = ("test", "dev") if split == "all" else (split,)
    out = {}
    seen = set()
    refs = {}
    for part in parts:
        keys = (HERE / (part + ".txt")).read_text().splitlines()
        for key in keys:
            assert key not in out
            out[key] = {m: [] for m in "SOA"}
        job, detail, sess = [
            read(DATA / (part + suffix + ".jsonl"))
            for suffix in ("", "-details", "-sessions")
        ]
        ident = read(HERE / ("identity-" + part + ".jsonl"))
        assert job.keys() == detail.keys() == sess.keys() == ident.keys()
        assert not seen.intersection(job)
        seen.update(job)
        for uid, j in job.items():
            d, a, i = detail[uid], sess[uid], ident[uid]
            label = j["task_name"]
            assert label in keys
            assert refs.setdefault(label, d["task_ref"]) == d["task_ref"]
            assert refs[label] and d["grade"] == j["reward"] == d["job_eval_reward"]
            header = a["header"]
            assert (header["name"], header["version"], header["model_name"]) == (
                i["agent"],
                i["version"],
                i["header"],
            )
            assert i["agent"] == j["agent_name"] and i["version"] == j["agent_version"]
            assert (
                a["session_sha256"] == i["session_digest"]
                and a["sha256"] == i["sha256"]
            )
            assert {z["model_name"]: z["n"] for z in a["by_model"]} == i["names"]
            assert a["unnamed_steps"] == 0
            assert a["agent"]["n"] == a["agent"]["reported"]["llm_call_count"]
            calls = a["agent"]["sum_reported"]["llm_call_count"]
            assert calls == a["agent"]["n"] == sum(i["names"].values())
            same = header["model_name"] == j["model_name"]
            strict = same and set(i["names"]) == {j["model_name"]}
            assert (a["class"] == 4) == strict
            m = NAMES[j["model_name"]]
            if m != "A":
                cost = F(j["cost_usd_decimal"])
                assert a["final"]["cost_source"] == "claude_code_estimate"
                assert a["final"]["cost_from_cli_result"] is True
                assert abs(cost - F(a["final"]["cost_usd"])) <= F(1, 10**7)
            else:
                # The entire Astra price column is deliberately disabled.
                cost = None
            out[label][m].append(
                {
                    "id": uid,
                    "pass_": d["grade"],
                    "spend": cost,
                    "calls": calls,
                    "attempts": 1,
                    "execution": F(d["agent_execution_us"], 10**6),
                    "whole": F(d["trial_us"], 10**6),
                    "output": j["output_tokens"],
                    "strict": strict,
                    "header": same,
                    "clean": j["retry_count"] == 0,
                }
            )
    assert all(len(v) == 5 for g in out.values() for v in g.values())
    return out


def restrict(data, field):
    gs = []
    for g in data.values():
        x = {k: [v for v in vs if not field or v[field]] for k, vs in g.items()}
        if x["S"] and x["O"]:
            gs.append(x)
    return gs


def run(g, plan):
    """Contributions of individual slots in independent random permutations.

    The probability of reaching an indicated slot conditional on its position
    involves drawing earlier failures WITHOUT that slot. A failed candidate
    thus need not have the same expected weight as a successful one.
    """
    counts = Counter()
    failures = {k: sum(1 - v["pass_"] for v in t) for k, t in g.items()}
    total = {k: F(0) for k in METRICS}
    total.update(wins=F(0))
    for system in plan:
        items = g[system]
        n = len(items)
        i = counts[system]
        assert i < n
        others = math.prod(
            F(math.comb(failures[j], c), math.comb(len(g[j]), c))
            for j, c in counts.items()
            if j != system
        )
        for r in items:
            remaining = failures[system] - (1 - r["pass_"])
            weight = F(math.comb(remaining, i), n * math.comb(n - 1, i)) * others
            total["wins"] += r["pass_"] * weight
            for k in METRICS:
                if weight:
                    total[k] = (
                        None
                        if r[k] is None or total[k] is None
                        else total[k] + weight * r[k]
                    )
        counts[system] += 1
    assert 1 - total["wins"] == math.prod(
        F(math.comb(failures[k], i), math.comb(len(g[k]), i)) for k, i in counts.items()
    )
    return total


def summarize(values):
    r = {k: average(v[k] for v in values) for k in values[0]}
    for k in ("spend", "calls", "execution"):
        r[k + "_per_pass"] = (
            r[k] / r["wins"] if r[k] is not None and r["wins"] else None
        )
    return r


def mixtures(summary, cap):
    """Task-independent mixtures have a two-strategy extreme optimum."""
    candidates = sorted(
        k for k in summary if len(set(k)) == 1 and "A" not in k and len(k) <= cap
    )
    budget = summary["SO"]["spend"]
    target = summary["SO"]["wins"]
    maxwin = []
    mincost = []
    for k in candidates:
        a = summary[k]
        if a["spend"] <= budget:
            maxwin.append((a["wins"], k, k, F(1)))
        if a["wins"] >= target:
            mincost.append((a["spend"], k, k, F(1)))
    for x, y in combinations(candidates, 2):
        a, b = summary[x], summary[y]
        for k, goal, out, metric in (
            ("spend", budget, maxwin, "wins"),
            ("wins", target, mincost, "spend"),
        ):
            if a[k] == b[k]:
                continue
            w = (goal - b[k]) / (a[k] - b[k])
            if 0 <= w <= 1:
                out.append((a[metric] * w + b[metric] * (1 - w), x, y, w))

    def result(v):
        return {"value": v[0], "first": v[1], "second": v[2], "fraction_first": v[3]}

    return {
        "max_fraction": result(max(maxwin)) if maxwin else None,
        "min_charge": result(min(mincost)) if mincost else None,
    }


def intervals(methods):
    """Paired percentile summaries with the primary set of task indices."""
    a, b = methods["SO"], methods["OS"]
    assert all(u["wins"] == v["wins"] for u, v in zip(a, b, strict=True))
    metrics = [
        ("SO", "OS", "calls", True),
        ("SO", "OS", "spend", True),
        ("SO", "SS", "wins", False),
        ("SO", "SSS", "wins", False),
        ("SO", "OO", "wins", False),
        ("SO", "O", "wins", False),
        ("AS", "SA", "execution", True),
        ("AS", "SA", "whole", True),
        ("AS", "SA", "calls", True),
        ("AS", "SA", "output", True),
        ("AS", "AA", "wins", False),
        ("AS", "AO", "wins", False),
    ]
    out = {}
    for x, y, k, ratio in metrics:
        rows = [
            (float(u[k]), float(v[k]))
            for u, v in zip(methods[x], methods[y], strict=True)
        ]
        rng = Random(261230)

        def stat(sample, ratio=ratio):
            u, v = zip(*sample, strict=True)
            return (
                100 * (1 - math.fsum(u) / math.fsum(v))
                if ratio
                else 100 * (math.fsum(u) - math.fsum(v)) / len(sample)
            )

        draws = sorted(stat(rng.choices(rows, k=len(rows))) for _ in range(10000))
        out[x + "_" + y + "_" + k] = {
            "value": stat(rows),
            "ci95": [draws[249], draws[9749]],
        }
    return out


def assignment(cost):
    """Integer shortest-augmenting-path algorithm for square minimization."""
    n = len(cost)
    assert n and all(len(row) == n for row in cost)
    u, v, p = ([0] * (n + 1) for _ in range(3))
    for i in range(1, n + 1):
        p[0] = i
        j = 0
        used = set()
        dist, prev = [None] * (n + 1), [None] * (n + 1)
        while p[j]:
            used.add(j)
            row = p[j]
            for c in range(1, n + 1):
                if c in used:
                    continue
                reduced = cost[row - 1][c - 1] - u[row] - v[c]
                if dist[c] is None or reduced < dist[c]:
                    dist[c], prev[c] = reduced, j
            nxt = min((d, c) for c, d in enumerate(dist) if c not in used)[1]
            delta = dist[nxt]
            for c in range(n + 1):
                if c in used:
                    u[p[c]] += delta
                    v[c] -= delta
                else:
                    dist[c] -= delta
            j = nxt
        while j:
            back = prev[j]
            p[j] = p[back]
            j = back
    # Check a primal and dual certificate for each solution.
    assert sorted(p[1:]) == list(range(1, n + 1))
    assert all(
        cost[i - 1][j - 1] >= u[i] + v[j]
        for i in range(1, n + 1)
        for j in range(1, n + 1)
    )
    assert all(cost[p[j] - 1][j - 1] == u[p[j]] + v[j] for j in range(1, n + 1))
    return [(p[j] - 1, j - 1) for j in range(1, n + 1)]


def matrices(gs, x, y, metric):
    out = []
    for g in gs:
        a, b = g[x], g[y]
        size = math.lcm(len(a), len(b))

        def cell(s, o):
            cs, co = s[metric], o[metric]
            forward = cs + (1 - s["pass_"]) * co
            reverse = co + (1 - o["pass_"]) * cs
            return (forward, reverse, max(s["pass_"], o["pass_"]))

        raw = [[cell(s, o) for o in b * (size // len(b))] for s in a * (size // len(a))]
        out.append(raw)
    return out


def extremes(gs, x="S", y="O", metric="spend", *, objective="order"):
    """Sharp bounds over all empirical couplings, using exact ratio steps."""
    mats = matrices(gs, x, y, metric)
    scale = math.lcm(*(len(m) for m in mats))
    multiplier = math.lcm(
        *(w.denominator for m in mats for row in m for t in row for w in t[:2])
    )

    if objective not in ("order", "oracle", "both_fail"):
        raise ValueError("Unknown objective")

    def cell(a, b, h):
        if objective == "oracle":
            a = min(a, b)
        elif objective == "both_fail":
            # Savings functional (B-A)/B becomes the failed-pair expenditure share.
            a = b * h
        return (int(a * multiplier), int(b * multiplier), h)

    mats = [[[cell(*t) for t in row] for row in m] for m in mats]

    def optimize(target):
        gain = cost = wins = 0
        for m in mats:
            best = assignment([[target(a, b, p) for a, b, p in row] for row in m])
            w = scale // len(m)
            for i, j in best:
                a, b, p = m[i][j]
                gain += w * (b - a)
                cost += w * b
                wins += w * p
        return gain, cost, F(wins, scale * len(mats))

    def solve(sign):
        q = F(0)
        tried = set()
        while q not in tried:
            tried.add(q)
            gain, cost, wins = optimize(
                lambda a, b, p, q=q: sign * ((b - a) * q.denominator - q.numerator * b)
            )
            assert cost > 0
            nxt = F(gain, cost)
            if nxt == q:
                return {
                    "pct": 100 * q,
                    "wins_here": wins,
                    "iterations": len(tried),
                    "exact": [q.numerator, q.denominator],
                }
            q = nxt
        raise ValueError("Ratio cycle")

    lo = optimize(lambda a, b, p: p)[2]
    hi = optimize(lambda a, b, p: -p)[2]
    pa = [average(r["pass_"] for r in g[x]) for g in gs]
    pb = [average(r["pass_"] for r in g[y]) for g in gs]
    assert lo == average(map(max, pa, pb))
    assert hi == average(min(1, a + b) for a, b in zip(pa, pb, strict=True))
    return {"minimum": solve(1), "maximum": solve(-1), "wins": [lo, hi]}


def acceptance(stats):
    """First-stage mistakes only. Final quality measured against the original grades."""
    rates = [F(i, 100) for i in (0, 1, 5, 10, 25, 50, 100)]

    def value(order, f, r):
        first, other = (stats[k] for k in order)
        both = stats[order]
        # First success discarded, second evaluated as usual.
        successes = (
            both["wins"]
            - f * (both["wins"] - first["wins"])
            - r * (both["wins"] - other["wins"])
        )
        charge = (
            first["spend"]
            + (1 - f) * (both["spend"] - first["spend"])
            + r * (other["spend"] - both["spend"] + first["spend"])
        )
        return {
            "true": successes,
            "wrong_stop": f * (1 - first["wins"]),
            "spend": charge,
            "per_true_pass": charge / successes if successes else None,
        }

    out = []
    for f, r in product(rates, repeat=2):
        so, os = (value(k, f, r) for k in ("SO", "OS"))
        assert so["true"] - os["true"] == (f - r) * (
            stats["S"]["wins"] - stats["O"]["wins"]
        )
        out.append({"false_accept": f, "false_reject": r, "SO": so, "OS": os})
    return out


def dominates(values):
    return {
        k: sorted(
            name
            for name, x in values.items()
            if x["spend"] is not None
            and x["wins"] >= v["wins"]
            and x["spend"] <= v["spend"]
            and (x["wins"] > v["wins"] or x["spend"] < v["spend"])
        )
        for k, v in values.items()
        if v["spend"] is not None
    }


def verify(stats, reference):
    for plan, obs in stats.items():
        if plan not in reference["policies"]:
            continue
        target = reference["policies"][plan]
        for k in set(target).intersection(obs):
            # Some incomplete Astra prices may never be reached (e.g. OA in dev).
            # Keep all comparisons involving that job unpriced here.
            if "A" in plan and k in ("spend", "spend_per_pass"):
                assert obs[k] is None
                continue
            assert (target[k] is None and obs[k] is None) or math.isclose(
                float(obs[k]), target[k], rel_tol=1e-12, abs_tol=1e-12
            ), (plan, k, obs[k], target[k])


def analyze(split):
    raw = sample(split)
    frozen = json.loads((HERE / f"results-{split}.json").read_text())
    out = {}
    for subset, field in (
        ("submitted", None),
        ("consistent", "strict"),
        ("header", "header"),
        ("no_retry", "clean"),
    ):
        gs = restrict(raw, field)
        plans = ["S", "O", "SO", "OS"]
        if subset == "submitted":
            plans = (
                list("SOA")
                + ["".join(t) for t in product("SOA", repeat=2)]
                + ["".join(t) for t in product("SO", repeat=3)]
                + [k * n for k in "SO" for n in (4, 5)]
            )
        methods = {k: [run(g, k) for g in gs] for k in plans}
        stats = {k: summarize(values) for k, values in methods.items()}
        if subset in frozen:
            verify(stats, frozen[subset])
        a, b = stats["SO"], stats["OS"]
        assert a["wins"] == b["wins"]
        saving = b["spend"] - a["spend"]

        def at_equal(k, factor, saving=saving, a=a, b=b):
            return saving * factor / (a[k] - b[k]) if a[k] != b[k] else None

        obs = {
            "tasks": len(gs),
            "slots": {k: sum(len(g[k]) for g in gs) for k in "SO"},
            "rows": stats,
            "saving_pct": 100 * saving / b["spend"],
            "execution_hour_value": at_equal("execution", 3600),
            "trial_hour_value": at_equal("whole", 3600),
            "charge_per_attempt": at_equal("attempts", 1),
            "matching": extremes(gs),
        }
        out[subset] = obs
        if subset == "submitted":
            obs.update(
                intervals=intervals(methods),
                gated=acceptance(stats),
                alternatives=dominates(stats),
                mixtures={str(k): mixtures(stats, k) for k in (2, 3, 5)},
                astra_timing=extremes(gs, "A", "S", "execution"),
                astra_calls=extremes(gs, "A", "S", "calls"),
                claude_calls=extremes(gs, "S", "O", "calls"),
                paired_per_task=[
                    {
                        "task": label,
                        "variables": {
                            k: {
                                m: methods[k][i][m]
                                for m in ("wins", "spend", "execution", "calls")
                            }
                            for k in (
                                "S",
                                "O",
                                "SO",
                                "OS",
                                "SS",
                                "SSS",
                                "OO",
                                "A",
                                "AS",
                                "SA",
                            )
                        },
                    }
                    for i, label in enumerate(raw)
                ],
            )
            for k in ("SO", "OS"):
                for r in obs["gated"]:
                    if r["false_reject"] == 0:
                        u = frozen["gate"][k]["uniform"]
                        expected = u.get(
                            str(float(r["false_accept"])), u.get(str(r["false_accept"]))
                        )
                        assert math.isclose(expected["wins"], float(r[k]["true"]))
                        assert math.isclose(expected["spend"], float(r[k]["spend"]))
            reference = frozen[subset]["paired"]["spend"]
            for a, b in zip(
                obs["intervals"]["SO_OS_spend"]["ci95"], reference["ci95"], strict=True
            ):
                assert math.isclose(a, b, abs_tol=1e-10)
    return out


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("split", choices=("dev", "test", "all"))
    if not __debug__:
        args.error("Use assertions")
    print(
        json.dumps(
            analyze(args.parse_args().split),
            indent=2,
            sort_keys=True,
            default=float,
            allow_nan=False,
        )
    )
