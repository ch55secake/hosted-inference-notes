"""Offline arithmetic and checksum verification using only the public supplement."""

import json
from hashlib import sha256
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FREEZE = "81fe3eccdcd14d6938d9dbb46fdb9f44d02c4db4679226af5953f11ea641c0d3"


def check(condition):
    if not condition:
        raise ValueError("supplement verification failed")


def near(a, b):
    check(isclose(a, b, abs_tol=2e-7, rel_tol=1e-8))


TRANSFER = "d052fb23b8bd443936ffd8de0e2b242279980894d7a4c73bc188da702d654fa0"
OUTPUTS = {
    "heldout.json": "95484a6d336ec883280851bb28f9a0358760ef900f10a81c8044f10e24e3c0f9",
    "corroboration.json": "43a10ab5447b8c00042099e3071345995b8b2378aef686f7913e319ffb87aade",
    "scope.json": "3708a03f89b65a759348474a7db0bd55a0894a30f0191cba341e3ad3d11bd7a2",
    "split-heldout.json": "9eac5d447ac19bc02fa03e71aa93c5d30298db65940a5d40ac96c4ffb28dd96f",
    "joint.json": "cd110616b799ed30fe243268f617834523a557a509534382ee8f884807745043",
}


def manifest_check(filename, digest):
    manifest = (ROOT / filename).read_bytes()
    check(sha256(manifest).hexdigest() == digest)
    for row in manifest.decode().splitlines():
        expected, name = row.split()
        check(sha256((ROOT / name).read_bytes()).hexdigest() == expected)


def joint_check(table, record):
    for name, spec in table.items():
        b = record["b"]
        p = b["passed"]
        counts = record["policies"][name]["counts"]
        check(spec["unresolved"] == counts["unknown"] + counts.get("same_uncertain", 0))
        f = spec["possible_additional_passes"]
        check(counts["unknown"] == counts["lost"] + f)
        for unit, field, scale in [
            ("calls", "calls", 1),
            ("tenths_microdollar", "reprice", 10**7),
        ]:
            value = spec[unit]
            before = round(b[field] * scale)
            after = before - round(counts[field] * scale)
            hist = value["sorted_positive_tails"]
            check(len(hist) == counts["lost"])
            # Independent dynamic program. For each number of remaining
            # passes, maximize calls over all subsets of forgone passes.
            remaining = {p: after}
            for length in reversed(hist):
                for passes, cost in list(remaining.items()):
                    remaining[passes - 1] = max(
                        remaining.get(passes - 1, 0), cost - length
                    )
            ratios = {k: v / k for k, v in remaining.items()}
            high = max(ratios.values())
            low = (after - value["additional_saving_cap"]) / (p + f)
            near(100 * (1 - high / (before / p)), value["lower_pct"])
            near(100 * (1 - low / (before / p)), value["upper_pct"])
            near(ratios[p - value["worst_losses"]], high)


def verify():
    manifest_check("freeze.sha256", FREEZE)
    manifest_check("split-freeze.sha256", TRANSFER)
    for filename, digest in OUTPUTS.items():
        check(sha256((ROOT / filename).read_bytes()).hexdigest() == digest)
    result = json.loads((ROOT / "heldout.json").read_text())
    audit = json.loads((ROOT / "corroboration.json").read_text())
    stats = result["models"]
    check(set(stats) == {"T", "G", "L", "M"})
    split = json.loads((ROOT / "split-heldout.json").read_text())
    scope = json.loads((ROOT / "scope.json").read_text())
    joint = json.loads((ROOT / "joint.json").read_text())
    for m, arm in {**stats, "T Split": split}.items():
        check(arm["tasks"] == 559 and arm["repositories"] == 11)
        b = arm["b"]
        n = b["runs"]
        c = b["calls"]
        p = b["passed"]
        d = b["reprice"]
        check(n == 3 * arm["tasks"])
        for name, row in arm["policies"].items():
            totals = row["counts"]
            saved = totals["calls"]
            lost = totals["lost"]
            dollars = totals["reprice"]
            check(c - saved == row["calls_cap"] and p - lost == row["passes_floor"])
            near(
                100 * ((c / p) - ((c - saved) / (p - lost))) / (c / p),
                row["calls_per_pass_pct"],
            )
            near(
                100 * ((d / p) - ((d - dollars) / (p - lost))) / (d / p),
                row["price_per_pass_pct"],
            )
            near(100 * lost / n, row["loss_pp"])
            if m in ("T", "T Split"):
                by_repo = zip(*(v["counts"] for v in row["per_repo"]), strict=True)
                for values, expected in zip(
                    by_repo, [c, d, p, saved, dollars, lost, n], strict=True
                ):
                    near(sum(values), expected)
            if m == "T" and name in scope:
                s = scope[name]
                check(s["calls"] == saved and s["attempts"] == totals["acted"])
                check(s["missing_responses"] == totals["format_errors"])
                check(s["ordinary_users_after"] == 0)
            if name == "on_error":
                item = audit["retry"].get(m, {})
                check(
                    item.get("acted", 0) == totals["acted"]
                    and item.get("saved", 0) == saved
                )
                check(lost == 0 and totals["fallback_overhead"] == 0)
        print(f"{m}  {c:,} archived calls, {p} passes in {n:,} runs")
    t = stats["T"]
    counts = t["policies"]["preview"]["counts"]
    histogram = audit["issue_frequency"]
    check(sum(row[0] for row in histogram) == 559)
    vector = [sum(row[0] * row[i] for row in histogram) for i in range(1, 5)]
    check(
        vector == [t["b"]["calls"], t["b"]["passed"], counts["calls"], counts["lost"]]
    )
    check(vector == [audit["terra"][k] for k in ["calls", "passes", "saved", "lost"]])
    check(
        sum((int(k) + 1) * v for k, v in audit["terminal_errors"].items())
        == counts["calls"]
    )
    for name, gain, loss in [("preview", 2, 0.5), ("preflight", 5, 2)]:
        spec = t["policies"][name]
        check(spec["calls_per_pass_pct"] >= gain and spec["loss_pp"] <= loss)
        check(spec["issue_interval"]["calls_per_pass_pct"][0] > 0)
        print(
            f"{name}  {spec['calls_cap']:,} calls at most, {spec['passes_floor']} passes at least, "
            f"{spec['calls_per_pass_pct']:.2f}% fewer calls per pass under replay assumptions"
        )
    check(scope["preview"]["patch_in_raw_output"] == counts["acted"])
    check(scope["all"]["three_steps"] == t["b"]["runs"])
    check(
        scope["preflight"]["git_check"] + scope["preflight"]["git_stat_only"]
        == t["policies"]["preflight"]["counts"]["checks"]
    )
    b = split["b"]
    check(sum(b.get("prompts_" + str(i), 0) for i in range(4)) == b["runs"])
    check(b["prompts_3"] == b["contract"] and b["count_mismatch"] == 0)
    for name, required in [("preview", 2), ("preflight", 5)]:
        spec = split["policies"][name]
        check(spec["calls_per_pass_pct"] < required)
        print(
            f"Split {name}  {spec['calls_per_pass_pct']:.3f}% fewer calls per pass, below {required}% threshold"
        )
    joint_check(joint["Single"], t)
    joint_check(joint["Split"], split)
    print(
        "Verified both freezes, grouped totals, audit and scope checks, thresholds and joint bounds."
    )


if __name__ == "__main__":
    verify()
