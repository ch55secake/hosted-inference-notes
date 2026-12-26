"""Verify aggregate results offline using a price-based independent budget bound."""

import json
from fractions import Fraction as Q
from itertools import combinations
from math import comb, isclose

from collect import frozen
from sources import HERE, check, sha

UNIT = 10**18


def close(a, b):
    if a is None or b is None:
        check(a is b, "missing metric")
    else:
        check(isclose(a, b, rel_tol=1e-12, abs_tol=1e-12), "metric mismatch")


def dual(points, limit2):
    """Largest value under a budget. Input uses doubled cost cap to represent fair coins."""
    if limit2 < 2 * min(c for c, _ in points):
        return None
    # Evaluate the breakpoints of the upper envelope of y_i + price * (budget - c_i).
    num, den = max(y for _, y in points), 1
    for (c, y), (d, z) in combinations(points, 2):
        dx, dy = d - c, z - y
        if dx * dy <= 0:
            continue
        if dx < 0:
            dx, dy = -dx, -dy
        h = max(2 * v * dx + (limit2 - 2 * u) * dy for u, v in points)
        if h * den < num * 2 * dx:
            num, den = h, 2 * dx
    return Q(num, den)


def metrics(tables, n, price=False):
    """Return all paired differences. Policies are (passes, tools, price)."""
    a, b = tables["AB"], tables["BA"]
    result = {"calls_delta": Q(b[1] - a[1], n)}
    for label, k, unit in [("calls", 1, 1)] + ([("usd", 2, UNIT)] if price else []):
        result[label + "_delta"] = Q(b[k] - a[k], n * unit)
        result[label + "_per_pass_delta"] = (
            Q(b[k] * a[0] - a[k] * b[0], a[0] * b[0] * unit) if a[0] and b[0] else None
        )
    if "AA" not in tables:
        return result
    result["switch_minus_repeat"] = Q(a[0] + b[0] - tables["AA"][0] - tables["BB"][0], 2 * n)
    points = [(tables[k][1], tables[k][0]) for k in ("A", "B", "AA", "BB")]
    for name, x, y in [("AB", a, a), ("BA", b, b), ("switch", a, b)]:
        best = dual(points, x[1] + y[1])
        result["budget_gap_" + name] = (Q(x[0] + y[0], 2) - best) / n if best is not None else None
    return result


def policy(row):
    n = row["denominator"]
    r = row["total"]
    check(r["calls"] == r["initial_calls"] + r["paid_retry_calls"], "call identity")
    check(r["tokens"] == sum(r[k] for k in ("fresh", "output", "write", "read")), "token identity")
    check(0 <= r["wins"] <= n <= r["starts"] <= 2 * n, "out of range")
    close(row["pass_rate"], r["wins"] / n)
    for key, v in r.items():
        if key == "wins":
            continue
        k, u = ("usd", UNIT) if key == "price" else (key, 1)
        close(row["mean_" + k], v / (u * n))
        if k in ("calls", "turns", "usd"):
            close(row[k + "_per_pass"], v / (u * r["wins"]) if r["wins"] else None)


def panel(name, r):
    reports = r["policies"]
    n = r["tasks"] * r["round_pairs"]
    check(sum(r["repositories"]) == r["tasks"], "stratum counts")
    tabs = {}
    for k, p in reports.items():
        policy(p)
        if k in ("switch", "repeat"):
            x, y = ("AB", "BA") if k == "switch" else ("AA", "BB")
            check(p["denominator"] == 2 * n, "mixture weights")
            for metric, value in p["total"].items():
                check(
                    value == reports[x]["total"][metric] + reports[y]["total"][metric],
                    "mixture total",
                )
            continue
        check(n == p["denominator"], "paired panel denominator")
        v = p["total"]
        check(("price" in v) == (name == "streams_price"), "ineligible charge result")
        tabs[k] = v["wins"], v["calls"], v.get("price", 0)
        first = reports[k[0]]["total"]
        check(first["calls"] == v["initial_calls"], "first payment")
        if len(k) == 2:
            check(
                v["starts"] == 2 * n - first["wins"] and v["wins"] >= first["wins"],
                "stopping identity",
            )
            if name not in {"streams_12", "streams_21", "concise_blocks"}:
                check(
                    v["paid_retry_calls"] + v["avoided_retry_calls"]
                    == reports[k[1]]["total"]["calls"],
                    "unpaid opportunities",
                )
    if name not in {"streams_12", "streams_21", "concise_blocks"}:
        check(tabs["AB"][0] == tabs["BA"][0], "success union")
    d = metrics(tabs, n, name == "streams_price")
    check(d.keys() == r["contrasts"].keys() == r["bootstrap"].keys(), "contrast coverage")
    for k, v in d.items():
        close(v, r["contrasts"][k])
        b = r["bootstrap"][k]
        check((b["undefined"] > 0) == (b["interval"] is None), "undefined interval")
        if b["interval"] is not None:
            check(b["interval"][0] <= b["interval"][1], "interval order")
    for k, e in r.get("frontier", {}).items():
        x = reports[k]
        if e is None:
            check(d["budget_gap_" + k] is None, "feasibility")
            continue
        beta = e["share"]
        s, t = reports[e["low"]], reports[e["other"]]
        check(
            0 <= beta <= 1
            and (1 - beta) * s["mean_calls"] + beta * t["mean_calls"] <= x["mean_calls"] + 1e-12,
            "mixture budget",
        )
        close(e["best"], (1 - beta) * s["pass_rate"] + beta * t["pass_rate"])
        close(e["gap"], x["pass_rate"] - e["best"])
        close(e["gap"], d["budget_gap_" + k])
    if name == "streams":
        p = r["primary"]
        m = p["grid"]
        check(sum(map(sum, m)) == r["tasks"] == 75, "agenda")
        pos = m[0][0] + m[2][2]
        neg = m[0][2] + m[2][0]
        check(
            pos == p["agree"] and neg == p["reverse"] and pos + neg == p["conditioning"],
            "discordances",
        )
        check((1 << (pos + neg)) == p["cases"], "possible allocations")
        check(p["tail"] == sum(comb(pos + neg, i) for i in range(neg + 1)), "sign tail")
        close(p["tail"] / p["cases"], p["p"])
        close((pos - neg) / 150, d["switch_minus_repeat"])
        loo = [(pos - neg - i * j) / 148 for i in (-1, 0, 1) for j in (-1, 0, 1) if m[i + 1][j + 1]]
        check(p["leave_one_out"] == [min(loo), max(loo)], "leave-one-out")
        check(
            p["supported"]
            == (p["p"] <= 0.05 and r["bootstrap"]["switch_minus_repeat"]["interval"][0] > 0),
            "decision",
        )


def read():
    frozen()
    results = json.loads((HERE / "results.json").read_bytes())
    standalone = json.loads((HERE / "standalone.json").read_bytes())
    check(len(results) == 17 and len(standalone) == 6, "panel count")
    for name, r in results.items():
        panel(name, r)
    for name, r in standalone.items():
        w = r["grade_pairs"]
        n = r["attempts_per_setup"]
        check(
            n == sum(map(sum, w))
            and r["A"]["passes"] == sum(w[1])
            and r["B"]["passes"] == w[0][1] + w[1][1],
            "unverified grade margins",
        )
        for k in ("A", "B"):
            obs = results[name]["policies"][k]
            close(r[k]["passes"] / n, obs["pass_rate"])
            close(r[k]["calls"] / n, obs["mean_calls"])
            close(r[k]["calls_per_pass"], obs["calls_per_pass"])
        a, b = r["A"], r["B"]
        d = r["contrasts"]
        close(d["pass_rate_B_minus_A"], (b["passes"] - a["passes"]) / n)
        close(d["calls_B_minus_A"], (b["calls"] - a["calls"]) / n)
        close(d["calls_per_pass_B_minus_A"], b["calls_per_pass"] - a["calls_per_pass"])
        close(d["ratio_of_rates"], b["calls_per_pass"] / a["calls_per_pass"])
    check_audit(standalone)
    check_rule(results)
    return results, standalone


def check_audit(standalone):
    rows = json.loads((HERE / "audit.json").read_bytes())
    check(len(rows) == 4, "original panels")
    for fn, r in rows.items():
        panel_id = fn.removeprefix("swe-").removesuffix(".ndjson")
        x = standalone["opus_all" if panel_id == "opus" else panel_id]
        check(
            r["pairs"] == x["attempts_per_setup"] and r["grade_pairs"] == x["grade_pairs"],
            "audit grades",
        )
        check(
            r["passed"] == x["A"]["passes"] + x["B"]["passes"] == 2 * r["pairs"] - r["flagged"],
            "audit flags",
        )
        check(
            0
            <= r["same_failure_summary_among_both_fail"]
            <= r["both_fail"]
            == x["grade_pairs"][0][0],
            "failure count",
        )
    b = rows["swe-builder.ndjson"]
    check(sum(b["lean_requests_lower_tied_higher"]) == b["pairs"], "amount comparison")
    check(all(0 <= v <= b["pairs"] for v in b["distinct_fields"].values()), "field comparison")


def check_rule(results):
    rows = json.loads((HERE / "by_repo.json").read_bytes())
    check(set(rows) == {"streams", "builder", "opus"}, "transfer scope")
    for panel_id, r in rows.items():
        base = results[panel_id]
        n = r["denominator"]
        check(
            r["tasks"] == base["repositories"] and n == base["policies"]["A"]["denominator"],
            "strata",
        )
        for i, s in enumerate(r["by_repo"]):
            check(s["single"] == s[("B", "A")[i]], "fixed ungated rule")
            if panel_id == "streams":
                ref = results[("streams_django", "streams_sympy")[i]]["policies"]
                for k, table in s.items():
                    policy_id = {"repeat_django": ("BB", "A")[i], "single": ("B", "A")[i]}.get(k, k)
                    check(
                        all(v == ref[policy_id]["total"][h] for h, v in table.items()),
                        "within repository",
                    )
        for k, total in r["totals"].items():
            for h, v in total.items():
                check(v == sum(z[k][h] for z in r["by_repo"]), "rule total")
                if k in base["policies"]:
                    check(v == base["policies"][k]["total"][h], "comparator total")
        for e, d in r["contrasts"].items():
            u, v = [r["totals"][k] for k in e.split("_minus_")]
            close(d["pass_rate"]["point"], (u["wins"] - v["wins"]) / n)
            close(d["calls"]["point"], (u["calls"] - v["calls"]) / n)
            close(d["calls_per_pass"]["point"], u["calls"] / u["wins"] - v["calls"] / v["wins"])


def manifest():
    return "".join(
        f"{sha(p.read_bytes())}  {p.name}\n"
        for p in sorted(HERE.iterdir())
        if p.is_file() and not p.name.startswith(".") and p.name != "SHA256SUMS"
    )


if __name__ == "__main__":
    check(manifest() == (HERE / "SHA256SUMS").read_text(), "release changed")
    read()
    print("Release, cell identities, standalone results, exact test and dual optima verified")
