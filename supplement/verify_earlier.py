"""Offline verification for papers 01–12, using only Python 3.11+.

Run python3 -E -s -S -B verify_earlier.py from the supplement. Only
the published analysis programs below execute, on private temporary
copies. No task programs, downloaded source or generated answers run.
Cross-checks on aggregate tables do not reconstruct missing observations.
"""

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

# In README order. Expected JSON files are deliberately absent from the
# temporary copy. Downstream scripts consume newly recomputed results.
COMMANDS = (
    ("canopy-next/measured.py", "measured.json"),
    ("canopy-next/replay.py", "replay.json"),
    ("canopy-next/diagnose.py", "diagnose.json"),
    ("canopy-next/replay.py", "original.json", "--old"),
    ("canopy-next/summary.py", "summary.json"),
    ("transfer/cover.py", "cover.json"),
    ("transfer/votes.py", "panels.json"),
    ("transfer/breadth.py", "breadth.json"),
    ("coverage.py", None),
    ("witness/frontier.py", "frontier.json"),
    ("witness/score.py", "scores.json"),
    ("answers-next/bill.py", None),
    ("research-mechanisms/score.py", "results.json"),
    ("research-lookahead/verify.py", None),
)
INPUTS = (
    "canopy-next/sim.py",
    "canopy-next/reviews.jsonl",
    "canopy/sizes.json",
    "transfer/pack.json",
    "transfer/votes.json",
    "folio/traffic.json",
    "witness/narrow.json",
    "witness/summary.json",
    "witness/measurements.json",
    "answers-next/evidence.json",
    "answers-next/paired.json",
    "research-mechanisms/he.jsonl",
    "research-mechanisms/apps.jsonl",
    "research-mechanisms/he-wide.jsonl",
    "research-mechanisms/apps-wide.jsonl",
    "research-lookahead/overlap.py",
    "research-lookahead/overlap.json",
)

# These three commands print reports instead of writing JSON.
REPORTS = {
    "coverage.py": """SWDE input reduction vs full: 63.78%
SWDE input reduction vs fixed: 16.66%
Accepted lists: 31692 of 31735 matched; 46 extra
All probes: $0.2619
Documents | baseline | replay | ceiling | saving
3 $0.3603 $0.0768 100.00% 78.68%
7 $0.9662 $0.7773 37.29% 19.55%
13 $5.7786 $5.6802 6.24% 1.70%
43 $31.8089 $31.7105 1.13% 0.31%
Patch tokens eligible after two prior examples: 0.60%
code/image 14.06%
code/plain 4.13%
code/reload 2.79%
code/stress 0.93%""",
    "answers-next/bill.py": """S 217 passes, 0.2363 cents/pass
S>B 224 passes, 0.2955 cents/pass
S>W 224 passes, 0.3016 cents/pass
S+B 240 passes, 0.488 cents/pass
S+W 243 passes, 0.492 cents/pass
0 USD/hour: {'first': 0.595612, 'enhanced': 1.468722, 'ratio': 2.212492, 'shared_break_even': 0.017098, 'marginal': 0.033581}
1 USD/hour: {'first': 1.743706, 'enhanced': 2.889147, 'ratio': 1.486626, 'shared_break_even': 0.02009, 'marginal': 0.044055}
2 USD/hour: {'first': 2.891801, 'enhanced': 4.309572, 'ratio': 1.337122, 'shared_break_even': 0.023081, 'marginal': 0.05453}
3 USD/hour: {'first': 4.039895, 'enhanced': 5.729997, 'ratio': 1.272593, 'shared_break_even': 0.026073, 'marginal': 0.065004}
4 USD/hour: {'first': 5.18799, 'enhanced': 7.150422, 'ratio': 1.236625, 'shared_break_even': 0.029065, 'marginal': 0.075478}
5 USD/hour: {'first': 6.336084, 'enhanced': 8.570847, 'ratio': 1.213691, 'shared_break_even': 0.032056, 'marginal': 0.085952}
O vs O>G 0.7351 shared cents/task at parity
O>G vs G 4.1542 shared cents/task at parity
O>G vs G>O 2.4035 shared cents/task at parity
G vs G>O 0.7394 shared cents/task at parity
Mean extra input tokens at model-only break-even: 2408""",
    "research-lookahead/verify.py": """all verified five cutoffs at seven depths
last_four_days verified five cutoffs at seven depths
107,402 chain-depth cases and 1,640,186 choices of retained waits""",
}


def read(name, base=HERE):
    return json.loads((base / name).read_text(encoding="utf-8"))


def compare(expected, actual, name):
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or expected.keys() != actual.keys():
            raise ValueError(f"Different fields in {name}")
        for key in expected:
            compare(expected[key], actual[key], f"{name}/{key}")
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            raise ValueError(f"Different lengths in {name}")
        for i, (x, y) in enumerate(zip(expected, actual, strict=True)):
            compare(x, y, f"{name}/{i}")
    elif isinstance(expected, float):
        if type(actual) not in (float, int) or not math.isclose(
            expected, actual, rel_tol=1e-11, abs_tol=1e-9
        ):
            raise ValueError(f"Different estimates in {name}: {expected} vs {actual}")
    elif type(expected) is not type(actual) or expected != actual:
        raise ValueError(f"Different values in {name}: {expected!r} vs {actual!r}")


def replay(root):
    for name in {*INPUTS, *(c[0] for c in COMMANDS)}:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / name, target)
    for script, output, *args in COMMANDS:
        path = Path(script)
        cwd = root / path.parent if script == "research-mechanisms/score.py" else root
        command = (root / path).relative_to(cwd)
        proc = subprocess.run(
            [sys.executable, "-E", "-s", "-S", "-B", str(command), *args],
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
            env={"PATH": os.defpath, "HF_HUB_OFFLINE": "1"},
        )
        if proc.returncode:
            raise SystemExit(f"{script} {args} failed\n{proc.stdout}\n{proc.stderr}")
        if output:
            result = path.with_name(output)
            compare(read(result), read(result, root), str(result))
        else:
            compare(REPORTS[script].splitlines(), proc.stdout.splitlines(), script)
        print("  ", script, *args, "OK", flush=True)


def check(condition, name):
    if not condition:
        raise ValueError(f"Inconsistent aggregate: {name}")


def rounded_sum(total, parts, digits, name):
    # Only for sums of *independently rounded* published money columns.
    # Each term, including the reported total, can lose half a unit.
    limit = (1 + len(parts)) * 0.5 * 10**-digits
    check(abs(total - sum(parts)) <= limit + 1e-9, name)


def history():
    """03–05. Reconcile money, call counts and paired test counts."""
    ladder = read("transfer/ladder.json")
    leases = read("transfer/leases.json")
    prices = read("relay/prices.json")
    overlap = read("research-lookahead/overlap.json")
    compare([20121, 309], [prices["n"], prices["segments"]], "04 history")
    compare(prices["n"], ladder["size"]["calls"], "03 calls")
    compare(prices["segments"], ladder["size"]["segments"], "03 segments")
    compare(prices["n"], overlap["all"]["none"]["calls"], "12 calls")
    traffic = read("folio/traffic.json")
    compare(16, len(traffic), "05 recovery scenarios")
    for scenario, row in traffic.items():
        compare(round(prices["base"], 5), row["base"], scenario)
        compare(round(100 * (1 - row["bill"] / row["base"]), 5), row["saved_pct"], scenario)
    for scenario in ("ideal", "miss5", "longer", "observed", "extra", "editing", "late"):
        table = ladder[scenario]
        compare(26, len(table), scenario)
        lo, hi = table["O"]["usd"], table["F"]["usd"]
        for route, row in table.items():
            tag = f"03 {scenario}/{route}"
            rounded_sum(row["usd"], [row["write"], row["read"], row["out"]], 5, tag)
            if route.startswith("FO-") and scenario not in ("editing", "late"):
                a = row["allocation"]
                compare(lo + a["f_share"] * (hi - lo), a["lottery_usd"], tag)
                compare((row["usd"] - lo) / (hi - lo), a["at_equal_usd"], tag)
    for mode, route in (("fable", "F"), ("opus", "O"), ("post", "FO-expiry"), ("after", "FO-edit")):
        # Same cost reported at four and five decimal places.
        check(abs(leases["all"][mode]["0"]["usd"] - ladder["ideal"][route]["usd"]) <= 0.000055001, mode)
    train = leases["train"]["fable"]
    best = min((k for k in train if k != "1h"), key=lambda k: train[k]["usd"])
    compare("3", best, "03 training refresh count")
    for mode, grid in leases["all"].items():
        compare(12, len(grid), mode)
        for key, row in grid.items():
            tag = f"03 {mode}/{key}"
            a, b = (leases[part][mode][key] for part in ("train", "test"))
            for k in ("pings", "switched", "hot", "new_turn", "none_before"):
                compare(a[k] + b[k], row[k], tag + "/" + k)
            for k in ("usd", "ping_usd", "tail_usd"):
                rounded_sum(row[k], [a[k], b[k]], 4, tag + "/" + k)
            if mode == "whole":
                for t in (a, b, row):
                    compare(int(best), t["budget"], tag)
    compare(
        [410.6524, 377.5153, 272.3442],
        [leases["test"][m][best]["usd"] for m in ("fable", "cold", "opus")],
        "03 holdout",
    )

    branches = read("relay/branches.json")
    compare(3, len(branches), "04 projects")
    for project in branches:
        seed = project["seed"]
        for hour in ("1", "3", "6"):
            tag = f"04 {project['name']}/{hour}"
            r = project["hours"][hour]
            for arm in ("A", "B"):
                compare(seed + r["new" + arm] - r["lost" + arm], r[arm.lower()], tag + arm)
            compare(seed + r["newA"] + r["newB"] - r["both"], r["seedUnion"], tag)
            check(max(r["a"], r["b"]) <= r["union"] <= r["seedUnion"] <= project["tests"], tag)
    print("   03–05 history, paired tests and recovery scenarios consistent", flush=True)


def policy_costs(policy):
    """08. Reprice whole-task policies from aggregate prompt, hit and output counts."""
    # Each rate pair gives fresh and generated prices per million tokens.
    # Reads cost 0.20 per million on the share that actually hits the cache.
    scenarios = (
        ("optimistic", (10, 40), (5, 20), 1, 0, 0),
        ("5pct_misses", (10, 40), (5, 20), 0.95, 0, 0),
        ("uncached", (8, 40), (4, 20), 0, 0, 0),
        ("equal_rates", (10, 40), (10, 40), 1, 0, 0),
        ("paid", (10, 40), (5, 20), 1, 0.25, 0.05),
    )
    compare(10, len(policy["totals"]), "08 whole-task policies")
    for mode, sender, receiver, hit, test, switch in scenarios:
        for arm, row in policy["totals"].items():
            bill = row["tests"] * test + row["switches"] * switch
            for column, rates in (("expensive_counts", sender), ("receiver_counts", receiver)):
                prompt, eligible, generated, _ = row[column]
                fresh, output = rates
                discount = hit * eligible * (fresh - 0.20)
                bill += (fresh * prompt + output * generated - discount) / 1e6
            expected = {"cost": round(bill, 4), "per_pass": round(bill / row["passes"], 4)}
            compare(expected, policy["rates"][mode][arm], f"08 {mode}/{arm}")


def handoff():
    """08. Pool the saved sender/receiver cells, keeping ledger subsets separate."""
    base = "research-continuations/"
    results, frontier, budgets, increment = (
        read(base + n + ".json") for n in ("results", "frontier", "budgets", "increment")
    )
    leases = read("transfer/leases.json")
    for label, split in (("all", "all"), ("holdout", "test")):
        for count in ("0", "3"):
            launch = leases[split]["launch"][count]
            row = increment[label + "-" + count]
            compare(launch["switched"], row["cold_new"], "08 launch switches")
            compare(
                launch["switched"] - launch["none_before"], row["positive_proxy"], "08 positive lengths"
            )
    compare({"qwen": 39, "gemma": 31, "devstral": 25}, results["audit"]["direct"], "08 direct")
    pairs = {
        "down": ("qwen>gemma", "qwen>devstral", "gemma>devstral"),
        "up": ("gemma>qwen", "devstral>qwen", "devstral>gemma"),
        "same": ("qwen>qwen", "gemma>gemma", "devstral>devstral"),
    }
    arms = ("raw_trace", "repo_only", "summary_notes", "structured_notes")
    for key, points, prefix in (
        ("matched", 133, "aligned"),
        ("matched_edit", 70, "first_edit"),
        ("matched_validation", 57, None),
        ("all_three_unresolved", 76, "unresolved"),
    ):
        d = results["direction"][key]
        compare(points, d["points"], key)
        for direction, cells in pairs.items():
            tag = f"08 {key}/{direction}"
            n = points * len(cells)
            totals = {arm: sum(d["cells"][c][arm] for c in cells) for arm in arms}
            if prefix:
                table = frontier[prefix + "_" + direction]
                compare(totals, {arm: table[arm]["passes"] for arm in arms}, tag)
            for arm in arms[1:]:
                row = d[arm][direction]
                compare(
                    [n, totals["raw_trace"], totals[arm]],
                    [row["n"], row["left"], row["right"]],
                    tag + "/" + arm,
                )
                paired(row, n, tag + "/" + arm)
    matched = results["direction"]["matched"]["repo_only"]["down"]
    compare(
        [194, 136, 67, 9], [matched[k] for k in ("left", "right", "wins", "losses")], "08 downshift"
    )
    for cohort, n, complete in (
        ("aligned", 399, 397),
        ("first_edit", 210, 210),
        ("unresolved", 228, 227),
        ("unresolved_first_edit", 132, 132),
    ):
        costs = frontier[cohort + "_costs"]
        compare([n, complete], [costs["n"], costs["ledger_n"]], cohort)
        for arm in (*arms, "clean_start"):
            row = costs[arm]
            for cap in ("raw_vs_arm", "raw_vs_arm_8192_and_32"):
                paired(row[cap], complete, f"08 {cohort}/{arm}/{cap}")
            i, h, o = (row[k] for k in ("all_input", "eligible", "output"))
            compare(round((25 * (i - h) + h + 100 * o) / 5e6, 4), row["model_usd"], arm + " model USD")
            compare(round((20 * i + 100 * o) / 5e6, 4), row["uncached_usd"], arm + " cold USD")
    cap = frontier["first_edit_costs"]
    compare(
        [65, 22, 33, 33, 24],
        [cap[a]["raw_vs_arm_8192_and_32"]["right"] for a in (*arms, "clean_start")],
        "08 32 calls and 8192 tokens",
    )
    policy_costs(results["policy"])
    totals = results["policy"]["totals"]
    # The Devstral column in budgets.py is Q>D, a handoff after the first edit.
    labels = {
        "qwen": "Q",
        "gemma": "G",
        "devstral": "Q>D",
        "bad_or_missing_restart": "G>Q-restart",
        "perfect_restart": "G>Q-perfect",
    }
    for axis in ("generated", "calls", "model_usd"):
        grid = budgets[axis]
        for arm in (*arms, *labels):
            curve = [grid[k][arm] for k in sorted(grid, key=float)]
            check(
                curve == sorted(curve)
                and 0 <= curve[0]
                and curve[-1] <= totals[labels.get(arm, arm)]["passes"],
                f"08 {axis}/{arm}",
            )
    print("   08 paired outcomes, costs and budget grids consistent", flush=True)


def paired(row, n, name):
    compare(n, row["n"], name)
    net = row["wins"] - row["losses"]
    compare(net, row["left"] - row["right"], name)
    compare(round(100 * net / n, 3), row["change_pp"], name)


def reader_cost(tokens):
    fresh, write, read_hit, visible, reasoning = tokens
    return (8 * fresh + 10 * write + 0.4 * read_hit + 40 * (visible + reasoning)) / 1e6


def exposure():
    """09. Check archived scores and charges without executing the fixtures."""
    root = "research-exposure/"
    coverage = read(root + "coverage.json")["source_cap_x1024_tokens"]
    for cap in ("4", "8", "16", "32", "64"):
        c = coverage[cap]
        repeat, cover = (c["arms"][k] for k in ("repeat6", "cover6"))
        compare([110, 561], [c["questions"], c["citations"]], "09 coverage")
        for field in ("source", "calls", "usd", "pooled", "hits"):
            compare(repeat[field], cover[field], cap + "/" + field)
        compare(cover["complete"] - repeat["complete"], c["gains"], cap)
        compare(c["gains"], sum(c["rescued_by_cited_files"].values()), cap)

    pilot = read(root + "pilot.json")
    compare(2, len(pilot["unpriced_incomplete_first_attempts"]), "09 unpriced pilot attempts")
    for name, row in pilot["policies"].items():
        compare(sum(row["per_function"].values()), row["correct_inputs"], name)
        compare(round(reader_cost(row["usage"]), 6), row["usd_standard"], name)
    compare(
        round(sum(reader_cost(r["tokens"]) for r in pilot["workers"].values()), 6),
        pilot["completed_usd_standard"],
        "09 completed pilot charges",
    )

    protocol = read(root + "holdout/protocol.json")
    first = read(root + "holdout/results.json")
    second = read("research-interfaces/pilot.json")
    follow = read("research-interfaces/protocol.json")
    compare(protocol["script_sha256"], follow["original_script"], "09 protocol link")
    compare(protocol["seed"], first["seed"], "09 CI seed")
    compare(
        [12, 127, 24, 127],
        [first["tasks"], first["tests_per_task"], second["trials"], second["checks_per_trial"]],
        "09 CI denominators",
    )
    compare(follow["trials"], second["trials"], "09 follow-up trials")
    for kind in ("repeat", "cross"):
        compare(protocol[kind], first["policies"][kind]["packets"], kind)
        compare(10376, sum(protocol["source_tokens"][k] for k in protocol[kind]), kind)
    compare(
        [7, 12, 12],
        [first["policies"][k]["tasks"] for k in ("repeat", "cross", "first_interface")],
        "09 CI",
    )
    for name, row in first["policies"].items():
        hits = row["per_task"]
        check(
            hits.keys() == protocol["assignments"].keys() and all(0 <= v <= 127 for v in hits.values()),
            name,
        )
        passed = sorted(k for k, v in hits.items() if v == 127)
        compare(passed, sorted(row["passed"]), name)
        compare([len(passed), sum(hits.values())], [row["tasks"], row["tests"]], name)
    for k, worker in second["workers"].items():
        compare(24, worker["reader_exact"], k)
        compare(follow["prompt_tokens"][k], worker["prompt_tokens"], k)
    compare(
        [16, 22, 24, 24, 24],
        [second["policies"][k]["tasks"] for k in ("three_way", "modal", "probe", "facts", "compact")],
        "09 follow-up",
    )
    compare(
        [2880, 2984],
        [second["policies"][k]["checks"] for k in ("three_way", "modal")],
        "09 follow-up partial checks",
    )
    for study, field in ((first, "packets"), (second, "calls")):
        workers = study["workers"]
        compare(
            round(sum(reader_cost(w["usage"]) for w in workers.values()), 6),
            study["total_priced_usd"],
            "09 total charges",
        )
        for name, row in study["policies"].items():
            usage = [workers[k]["usage"] for k in row[field]]
            compare(0, row["unpriced"], name)
            compare(round(sum(map(reader_cost, usage)), 6), row["priced_usd"], name)
            if field == "packets":
                compare([sum(col) for col in zip(*usage, strict=True)], row["usage"], name)
            else:
                check(127 * row["tasks"] <= row["checks"] <= 127 * 24 - (24 - row["tasks"]), name)
    audit = read("research-interfaces/audit.json")
    original = read(root + "holdout/ambiguity.json")
    compare(8640, audit["tuples"], "09 configurations")
    compare(audit["tuples"], original["combinations"], "09 configuration link")
    compare(
        audit["behaviors_checked"], audit["distinct_routes"] * audit["distinct_jobs"], "09 behaviors"
    )
    for key, probe in audit["probes"].items():
        compare(
            sum(probe["distinct_true_targets_per_pair"].values()), probe["distinct_draft_pairs"], key
        )
    default = audit["probes"]["127"]
    compare(original["draft_pairs"], default["distinct_draft_pairs"], "09 default draft pairs")
    compare(
        original["unique_joint_answer_pairs"],
        default["distinct_true_targets_per_pair"]["1"],
        "09 unique answers",
    )
    compare(
        {"1": audit["behaviors_checked"]},
        audit["probes"]["124"]["distinct_true_targets_per_pair"],
        "09 probe draft pairs",
    )
    print("   09 coverage, CI outcomes and reader charges consistent", flush=True)


def repair_bill(row, name):
    i, o = row["repair_in"], row["repair_out"]
    compare(round((0.15 * i + 0.60 * o) / 1e6, 6), row["repair_usd"], name)
    amount = 0.15 * (i + row["loc_in"]) + 0.60 * (o + row["loc_out"])
    compare(round(amount / 1e6, 6), row["with_loc_usd"], name + " incl. localization")


def repair_pair(row, n, a, b, name):
    compare(a - b, row["gains"] - row["losses"], name)
    compare(round(100 * (a - b) / n, 2), row["pp"], name)


def repairs():
    """10. Check recorded repair counts, costs and averages across run pairs."""
    data = read("research-repair/results.json")
    for key in ("oracle", "native_all", "native_common", "equal_prompt"):
        group = data[key]
        ledger = group["estimates"]
        for name, row in ledger.items():
            repair_bill(row, key + "/" + name)
        for name, row in group["paired"].items():
            a, b = name.split(" vs ")
            repair_pair(row, group["n"], ledger[a]["passes"], ledger[b]["passes"], key + "/" + name)
    earlier = read("answers-next/evidence.json")["flash"]
    for model in ("O", "G"):
        row = data["oracle"]["estimates"][model]
        for field, key in (
            ("solved", "passes"),
            ("input", "repair_in"),
            ("output", "repair_out"),
            ("tested", "tested"),
            ("tests", "test_s"),
        ):
            compare(earlier[model][field], row[key], "07 and 10 " + model + "/" + field)
    for key, base, switched, revised in (("deepseek", 180, 76, 206), ("qwen", 122, 101, 152)):
        row = data["first_file"][key]
        compare(
            [413, base, switched, revised],
            [row["n"], row["passes"]["N"], row["switched"], row["passes"]["M"]],
            key,
        )
        repair_pair(row["M_vs_N"], row["n"], revised, base, key)
        compare(row["wins"], row["M_vs_N"]["gains"], key)
        both = data[key]["all"]
        repair_pair(both["G_vs_O"], both["n"], both["G"], both["O"], key + " graph")
    budget = data["native_budget"]
    m, n = budget["M"], budget["N"]
    for key, passes in data["first_file"]["deepseek"]["passes"].items():
        compare(passes, data["native_all"]["estimates"][key]["passes"], "10 first-file " + key)
    compare(data["native_all"]["estimates"]["N"], n, "10 native baseline")
    compare(data["native_all"]["n"], sum(budget["cap_tasks"].values()), "10 capped sample")
    compare({"3072": 11, "4096": 1}, budget["cap_folds"], "10 folds")
    for key in ("M", "N", "N_same_cap", "A_same_cap"):
        repair_bill(budget[key], "10 capped " + key)
    repair_pair(budget["M_vs_N"], budget["n"], m["passes"], n["passes"], "10 capped")
    compare(200, m["passes"], "10 capped resolutions")
    extra, saved = m["repair_in"] - n["repair_in"], n["repair_out"] - m["repair_out"]
    compare(round(extra / saved, 4), budget["min_output_input_rate_ratio"], "10 price ratio")
    compare(saved - extra / 4, budget["output_slack_at_4x"], "10 slack")
    for cap, table in data["cap_sensitivity"].items():
        for key in ("N", "A", "M"):
            repair_bill(table[key], cap + "/" + key)
        for field, base in (("M_vs_N_original", n), ("M_vs_N_same_cap", table["N"])):
            repair_pair(
                table[field], budget["n"], table["M"]["passes"], base["passes"], cap + "/" + field
            )
    g = data["gemini"]
    main, yes, no = g["main"], g["matching_discussion"], g["other"]
    compare(181, main["n"], "10 Gemini")
    compare(main["n"], yes["n"] + no["n"], "10 Gemini partition")
    for rule in ("keep", "drop"):
        compare([a + b for a, b in zip(yes[rule], no[rule], strict=True)], main[rule], rule)
        for group in (main, yes, no):
            compare(sum(group[rule]) / len(group[rule]), group[rule + "_mean"], rule)
    grid = [[a + b for b in no["drop"]] for a in yes["keep"]]
    compare(grid, main["gate_by_run_pair"], "10 gate")
    gate = main["policies"]["gate"]
    compare(yes["n"], gate["kept"], "10 gate kept")
    compare(yes["keep_mean"] + no["drop_mean"], gate["mean_passes"], "10 gate average")
    print("   10 repair rates, tariffs and paired-run means consistent", flush=True)


def main():
    history()
    handoff()
    exposure()
    repairs()
    with tempfile.TemporaryDirectory(prefix="verify-earlier-") as directory:
        replay(Path(directory))
    print("   01–12 checked 11 regenerated JSON files and 3 printed reports", flush=True)


if __name__ == "__main__":
    main()
