"""Secondary diagnostics from confirmed proposals. No new choice or evaluation."""

from collections import Counter
from math import comb

from records import schedule
from rule import clean


def uniform_errors(n, errors, draw):
    """Exact reference distribution for sampling without replacement.

    Integer arithmetic avoids floating point shifts at percentile boundaries.
    The allocation is hypothetical. These are no confidence limits for a future
    population, and no assumptions about independence between labels are needed.
    """
    if not 0 <= errors <= n or not 0 <= draw <= n:
        raise ValueError("Invalid sampling counts")
    denominator = comb(n, draw)
    low, high = max(0, draw - (n - errors)), min(draw, errors)
    cumulative = 0
    bounds = []
    for i in range(low, high + 1):
        mass = comb(errors, i) * comb(n - errors, draw - i)
        cumulative += mass
        for rank in (1, 39):
            if 40 * (cumulative - mass) < rank * denominator <= 40 * cumulative:
                bounds.append(i)
    assert cumulative == denominator and len(bounds) == 2
    return {"central95": bounds, "mean": draw * errors / n if n else 0}


def matched(subset):
    awarded = [s for s in subset if "guard" in s.route["skip"]]
    n, k = len(subset), len(awarded)

    def err(v):
        return v.result("7", True, "reserved") == "false"

    errors = sum(map(err, subset))
    distribution = uniform_errors(n, errors, k)
    rate = k / n if n else 0
    expected = {}
    for size in ("7", "4"):
        model_states = [(err(s), s.result(size, False, "reserved")) for s in subset]
        expected[size] = {
            "gains": rate
            * sum(not bad and old != "solved" for bad, old in model_states),
            "losses": rate * sum(bad and old == "solved" for bad, old in model_states),
        }
    return {
        "pool": n,
        "errors": errors,
        "take": k,
        "observed_errors": sum(map(err, awarded)),
        "random_errors": distribution,
        "random_switches": expected,
    }


def reason(r):
    if r["search"]["n"] == 2:
        return "pair"
    cuts = r["drop"]
    if any(not clean(d) for d in cuts):
        return "interruption"
    if any(not d["n"] for d in cuts):
        return "empty"
    if any(d["sha"] != r["search"]["sha"] for d in cuts):
        return "different_first"
    if any(d["n"] != r["search"]["n"] for d in cuts):
        return "different_count"
    return "stable"


def diagnostic_report(samples):
    possible = [v for v in samples if v.route["probe"] is not None]
    accepted = [v for v in possible if "all" in v.route["skip"]]
    larger = [v for v in accepted if v.route["search"]["n"] > 2]
    groups = {}
    cuts = Counter()
    for v in possible:
        r = v.route
        group = reason(r)
        for d in r["drop"]:
            cuts["trials"] += 1
            if not clean(d):
                cuts["interrupted"] += 1
            elif not d["n"]:
                cuts["empty"] += 1
                cuts["empty_after_some_trials"] += bool(d["examined"])
            else:
                cuts["positive"] += 1
                cuts["positive_smaller"] += d["n"] < r["search"]["n"]
                cuts["positive_same_n_other_first"] += (
                    d["n"] == r["search"]["n"] and d["sha"] != r["search"]["sha"]
                )
        entry = groups.setdefault(group, Counter())
        entry["total"] += 1
        entry["deletion_us"] += sum(d["wall_us"] for d in r["drop"])
        entry["probe_eligible"] += schedule(r, "probe").confirm
        if "all" in r["skip"]:
            bad = v.result("7", True, "reserved") == "false"
            entry["confirmed"] += 1
            entry["wrong"] += bad
            for size in ("7", "4"):
                old = v.result(size, False, "reserved")
                entry[size + "_gains"] += not bad and old != "solved"
                entry[size + "_losses"] += bad and old == "solved"
    return {
        "groups": groups,
        "deletions": cuts,
        "matched_all": matched(accepted),
        "matched_larger": matched(larger),
        "guard_and_probe": sum(
            "guard" in v.route["skip"] and "probe" in v.route["skip"] for v in possible
        ),
        "stable_pairs": sum(
            v.route["search"]["n"] == 2 and "stable" in v.route["skip"]
            for v in possible
        ),
        "zero_probes": sum(v.route["probe"].get("probes") == 0 for v in possible),
    }
