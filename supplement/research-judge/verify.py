"""Check the planned analyses from release-only aggregate cells and counters."""

import argparse
import json
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from math import isclose

from fetch import HERE, check
from panels import frozen


def same(actual, wanted):
    check(isclose(actual, wanted, rel_tol=1e-12, abs_tol=1e-12), "aggregate mismatch")


def check_time(row, n, w, oracle):
    same(row["attempts"], row["retries"] + n)
    same(row["mean_starts"], row["attempts"] / n)
    same(row["wins"], w + row["gained"] - row["lost"])
    same(row["missed"], oracle - row["wins"])
    same(row["pass_rate"], row["wins"] / n)
    same(row["mean_seconds"], row["usec"] / n / 10**6)
    same(row["seconds_per_success"], row["usec"] / row["wins"] / 10**6)


def grouped(agg, m, n, policy, w, oracle):
    cells = [(f, s, a) for f, s, a, r in agg["cells"] for _ in range(r)]
    check(len(cells) * m * (m - 1) == n, "wrong task count")
    check(
        agg["passes"] * (m - 1) == w == sum(s * (m - 1) for _, s, _ in cells),
        "wrong marginal passes",
    )
    check(
        agg["alerts"] == sum(f for f, _, _ in cells)
        and agg["alert_passes"] == sum(a for _, _, a in cells),
        "wrong alert counts",
    )
    check(oracle == w + sum(s * (m - s) for _, s, _ in cells), "wrong oracle")
    check(policy["retries"] == agg["alerts"] * (m - 1) == policy["switches"], "wrong retry price")
    check(policy["gained"] == sum((f - a) * s for f, s, a in cells), "wrong gain count")
    check(policy["lost"] == sum(a * (m - s) for f, s, a in cells), "wrong displacement count")
    check_time(policy, n, w, oracle)
    signs = agg["tasks"]
    check(
        signs["mixed_both"] == sum(0 < f < m and 0 < s < m for f, s, a in cells), "wrong variation"
    )
    check(signs["mixed_alert"] == sum(0 < f < m for f, s, a in cells), "wrong flag variation")
    check(signs["mixed_grade"] == sum(0 < s < m for f, s, a in cells), "wrong grade variation")
    for label, direction in (("positive", 1), ("negative", -1), ("tied", 0)):
        check(
            signs[label]
            == sum((f * s > m * a) - (f * s < m * a) == direction for f, s, a in cells),
            "wrong sign count",
        )
    # Enumerate the success placements within each task rather than using a hypergeometric formula.
    dist = Counter({0: 1})
    for f, s, _ in cells:
        positions = [sum(i < f for i in wins) for wins in combinations(range(m), s)]
        nxt = Counter()
        for value, count in dist.items():
            for a in positions:
                nxt[value + a] += count
        dist = nxt
    e = agg["exact"]
    a = agg["alert_passes"]
    check(
        e["minimum"] == min(dist) and e["maximum"] == max(dist) and e["observed"] == a,
        "inexact support",
    )
    check(
        e["tail"] == sum(count for k, count in dist.items() if k <= a)
        and e["total"] == sum(dist.values()),
        "inexact test",
    )
    same(e["p"], e["tail"] / e["total"])
    return cells


def aggregate(name, r):
    m = r["m"]
    n = r["pairs"]
    check((m, n) == ((3, 300) if name == "zero" else (5, 800)), "wrong cohort")
    check(n == r["tasks"] * m * (m - 1), "wrong panel size")
    h = r["receipts"]
    check(
        h["matched"] == h["direct"] + h["wrapped"] + h["running"] + h["unknown"],
        "bad status counts",
    )
    check(
        h["exec_command"] + h["write_stdin"]
        == h["matched"]
        == h["all_results"] - h.get("non_shell", 0),
        "shell join",
    )
    check(
        h["trials"] == h["strict_labels"] == m * r["tasks"] and not h["below_three_exits"],
        "trial completeness",
    )
    rules = r["policies"]
    base = rules["first"]
    w = base["wins"]
    t0 = base["usec"]
    oracle = rules["reliable"]["wins"]
    gate = rules["replace"]
    cells = grouped(r["alert"], m, n, gate, w, oracle)
    for policy in rules.values():
        check_time(policy, n, w, oracle)
    check(not base["retries"] and rules["reliable"]["retries"] == n - w, "purchase identity")
    matrix = r["count_by_fail_pass"]
    check(
        sum(sum(row) for row in matrix) == h["trials"]
        and sum(row[1] for row in matrix) == r["alert"]["passes"],
        "exit contingency",
    )
    check(
        sum(sum(row) for row in matrix[1:]) == r["alert"]["alerts"]
        and sum(row[1] for row in matrix[1:]) == r["alert"]["alert_passes"],
        "alert contingency",
    )
    clear = rules["clear"]
    check(
        clear["wins"] == gate["wins"]
        and clear["switches"] == sum(f * (m - f) for f, s, a in cells),
        "tie identity",
    )
    check(clear["gained"] == sum((f - a) * (s - a) for f, s, a in cells), "clear gain")
    check(clear["lost"] == sum(a * (m - f - s + a) for f, s, a in cells), "clear loss")
    check(clear["usec"] == gate["usec"] == rules["fewer"]["usec"], "gate cost mismatch")
    check(
        rules["always_fewer"]["wins"] == rules["fewer"]["wins"]
        and rules["always_fewer"]["usec"] == 2 * t0,
        "always check",
    )
    for key, metric in [("blind_starts", "retries"), ("blind_time", "usec")]:
        b = rules[key]
        q = Fraction(*b["fraction"])
        same(b[metric], gate[metric])
        same(b["retries"], n * q)
        same(b["usec"], t0 * (1 + q))
        same(b["gained"], (oracle - w) * q)
        same(b["lost"], b["gained"])
    loo = [(gate["wins"] - w - f * s + m * a) / (n - m * (m - 1)) for f, s, a in cells]
    check(r["leave_one_out"] == [min(loo), max(loo)], "leave one out")
    for v in r["sensitivity"].values():
        grouped(v, m, n, v["policy"], w, oracle)
    ceilings = r["post_hoc_ceiling"]
    count = ceilings["count"]
    check(
        sum(count["added_usec"]) == t0 and sum(map(sum, count["cell_counts"])) == n,
        "first state totals",
    )
    for a in range(4):
        check(sum(count["cell_counts"][a]) == (m - 1) * sum(matrix[a]), "row count")
        check(
            count["max_by_count"][a] == sum(max(0, x) for x in count["cell_gain"][a]), "cell gain"
        )
        for b in range(4):
            check(
                count["cell_counts"][a][b] == count["cell_counts"][b][a],
                "asymmetric pair frequency",
            )
            check(count["cell_gain"][a][b] == -count["cell_gain"][b][a], "second-choice gain")
    check(sum(count["max_by_count"]) == count["max_gains"], "count bound")
    check(
        count["max_gains"]
        <= ceilings["task_codes"]["max_gains"]
        <= ceilings["slot"]["max_gains"]
        == oracle - w,
        "nested bounds",
    )
    for ceiling in ceilings.values():
        same(
            ceiling["best_seconds_per_success"],
            (t0 + ceiling["best_added_usec"]) / (w + ceiling["best_gains"]) / 10**6,
        )
        check(
            ceiling["max_gains"] <= ceiling["different_state_discordant"] <= oracle - w,
            "state discordance bound",
        )
        if (
            not ceiling["cheapest_increment_seconds"]
            or ceiling["cheapest_increment_seconds"] >= base["seconds_per_success"]
        ):
            check(ceiling["best_retries"] == 0, "dominated purchase")
    if name == "terminal":
        d = r["post_hoc_no_platform_retry"]
        check(d["pairs"] == 20 * d["tasks"], "task exclusion")
        for rule in ("first", "replace"):
            check_time(
                d[rule], d["pairs"], d["first"]["wins"], d["first"]["wins"] + d["first"]["missed"]
            )


def verified():
    frozen()
    r = json.loads((HERE / "summary.json").read_text())
    check(set(r) == {"zero", "terminal"}, "missing cohort")
    for name, results in r.items():
        aggregate(name, results)
    return r


def manifest():
    paths = sorted(
        p
        for p in HERE.iterdir()
        if p.is_file() and p.name != "SHA256SUMS" and not p.name.startswith(".")
    )
    result = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in paths)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", action="store_true", help="print a candidate release manifest")
    if ap.parse_args().manifest:
        print(manifest(), end="")
    else:
        check((HERE / "SHA256SUMS").read_text() == manifest(), "release file change")
        verified()
        print(
            "Release digests, paired identities, exact tails, sensitivity and bound checks passed"
        )
