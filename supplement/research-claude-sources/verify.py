"""Recount the release. --raw independently rebuilds each panel from inputs."""

import argparse
import csv
import json
import math
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).resolve().parent
LEVELS = ("low", "medium", "high", "xhigh")
ASTRA = "gpt-6.3-astra"
OPUS = "claude-opus-5-5"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def near(a, b):
    check(math.isclose(a, b, abs_tol=1e-8, rel_tol=1e-11), f"numeric mismatch {a}, {b}")


def envelope(c, q, b):
    """Independent dual. Minimize over the nonnegative price of one dollar."""
    if b + 1e-11 < min(c):
        return None
    slopes = {0.0}
    for i, ci in enumerate(c):
        for j, cj in enumerate(c):
            if ci > cj and q[i] > q[j]:
                slopes.add((q[i] - q[j]) / (ci - cj))
    return min(max(x + mu * (b - y) for x, y in zip(q, c, strict=True)) for mu in slopes)


def ratio_check(result, constants, price="bill"):
    c = [v[price] for v in constants.values()]
    q = [v["score"] for v in constants.values()]
    optimum = envelope(c, q, result["spend"])
    near(result["frontier"], optimum)
    near(result["gap"], result["score"] - optimum)
    i = constants[result["first"]]
    j = constants[result["second"]]
    w = result["weight"]
    check(0 <= w <= 1, "bad mixture")
    near((1 - w) * i["score"] + w * j["score"], optimum)
    check((1 - w) * i[price] + w * j[price] <= result["spend"] + 1e-8, "infeasible mixture")


def aggregate(results, audit):
    pin_files = {
        "reservation.md": "cc9528676cad96244309715e1f36e05b439e47a2636933d122cf7c739f975a0e",
        "protocol.md": "5b7d871e7918f8260f20941cb7c5151666e5de91129e0e40088369bd789cbc76",
        "usage-clarification.md": "628ab16c0b92e02009eb4cad06157f5526c130c90e11e199b96794592fbcf15d",
        "pins.json": "f6ac04d8510ea38fbe5b720a43e0db3f7bf450597d9ebff914b9771439931fda",
        "opus-pins.json": "5cd8d5da0f95370238c7be2eb7415ca2f2849bea570b7bfa6fb16996aa5b6990",
    }
    for path, digest in pin_files.items():
        check(sha256((HERE / path).read_bytes()).hexdigest() == digest, "unexpected plan or pins")
    check(len(results) == 12, "wrong number of panels")
    for key, r in results.items():
        section, model, task, group = key.split("/")
        n = r["n"]
        check(sum(r["assignment"].values()) == n == r["dispatch"]["n"], "assignment totals")
        check(r["incomplete_projects"] == 0, "incomplete project")
        full = 55 if section == "development" else 110
        check(n <= full if group == "strict" else n == full, "bad panel size")
        if group != "strict":
            check(r["owners"] == (52 if full == 55 else 102), "owner count")
        small = r["groups"]["low"]
        large = r["groups"]["medium"]
        for part in (small, large):
            check(part["wins"] + part["ties"] + part["losses"] == part["n"], "paired signs")
            near(part["delta_q"], part["medium"]["score"] - part["low"]["score"])
            near(part["delta_cost"], part["medium"]["bill"] - part["low"]["bill"])
        p = large["n"] / n
        for field, t in (("score", "score"), ("spend", "bill")):
            near(r["dispatch"][field], (1 - p) * small["low"][t] + p * large["medium"][t])
            for level in LEVELS[:2]:
                near(r["constants"][level][t], (1 - p) * small[level][t] + p * large[level][t])
        ratio_check(r["dispatch"], r["constants"])
        chord = r["chord"]
        w = chord["weight"]
        a, b = (r["constants"][k] for k in LEVELS[:2])
        near(r["dispatch"]["spend"], (1 - w) * a["bill"] + w * b["bill"])
        near(chord["lift"], r["dispatch"]["score"] - ((1 - w) * a["score"] + w * b["score"]))
        near(chord["additional_frontier"], chord["lift"] - r["dispatch"]["gap"])
        if section == "evaluation":
            s = r["stability"]
            check(
                s["replicates"] == 10000 and s["infeasible"] == 0 and s["deletion_infeasible"] == 0,
                "bootstrap totals",
            )
            check(s["p025"] <= s["p975"] and s["owners"] == r["owners"], "stability")
            for label, check_result in r["checks"].items():
                if label not in ("below_25", "positive_scores"):
                    ratio_check(
                        check_result,
                        r["constants"],
                        price=label if label in ("top", "repeated", "full_reads") else "bill",
                    )
            if model == ASTRA:
                check(r["capacity"]["feasible"] == n - 1, "wrong number of capacities")
                for x in r["capacity"]["quartiles"]:
                    ratio_check(x, r["constants"])
    for model, n, events, matched in [(ASTRA, 1320, 37601, 37601), (OPUS, 990, 62200, 62180)]:
        total = Counter()
        for key, tally in audit.items():
            if model in key:
                total.update(tally)
        check(
            total["records"] == total["header_match"] == total["launch_match"] == n, "record count"
        )
        check(
            total["calls"] == events and total["id_paired"] == total["receipts"] == matched,
            "link count",
        )
        if model == ASTRA:
            check(
                total["turns"] == n and total["receipt_content_match"] == matched,
                "Astra turn total",
            )
            check(
                total["exact_command_output"] == matched - 1 and total["nonzero_exit"] == 2595,
                "Astra commands",
            )
            check(total["event_model_present"] == 0, "Astra model evidence")
        else:
            check(
                total["strict"] == 975 and total["older_in_aggregate"] == total["older_48"] == 15,
                "Opus provenance",
            )
            check(
                total["assistant_older_tags"] == 1696 and total["assistant_older_nested"] == 0,
                "Opus mixed versions",
            )
            check(
                total["last_local_matches_top"] == 990 and total["cli_results"] == 1095,
                "result-level usage",
            )
            check(
                total["changing_snapshot_sessions"] == 2 and total["multiple_results"] == 33,
                "session count",
            )
            check(total["top_under"] == 109 and total["top_below_half"] == 58, "local usage counts")
            check(
                total["public_matches_top"] == 330 and total["public_matches_cli"] == 165,
                "cost sources",
            )
            for label, expected in [
                ("last_local", 4303.4996966),
                ("aggregate", 6761.7292114),
                ("repeated", 10801.7068584),
            ]:
                near(total[label + "_ticks"] / 5_000_000, expected)
        check(
            not any(value for k, value in total.items() if k.endswith("mismatch")),
            "unexpected audit disagreement",
        )
    print("Verified 12 panels, price-constrained optima by duality, provenance and receipt totals.")


def independent(root, results):
    """Alternative score, usage, eligibility and owner deletion calculations."""
    spec_tree = json.loads((root / "astra63" / "spec.json").read_bytes())
    sizes = {
        v["path"].split("/")[0]: v["size"]
        for v in spec_tree["tree"]
        if v["path"].endswith("/spec.md")
    }
    check(len(sizes) == 165, "wrong input count")
    rows = json.loads(
        "{" + ",".join((root / "opus55" / "published.txt").read_text().splitlines()) + "}"
    )
    data = {}
    for model, levels in [(ASTRA, LEVELS), (OPUS, LEVELS[:3])]:
        for e in levels:
            public = {v[0]: v for v in rows[f"{model}_{e}"]["rows"]}
            check(set(public) == set(sizes), "unexpected grade identifiers")
            if model == ASTRA:
                with (root / "astra63" / e / "scores.csv").open() as handle:
                    export = {v["instance_id"]: v for v in csv.DictReader(handle)}
            for t in ("codegen", "testgen"):
                for key, record in public.items():
                    q = float(record[5 if t == "codegen" else 1])
                    if model == ASTRA:
                        row = export[key]
                        col = "score_pct" if t == "codegen" else "mutation_score_pct"
                        near(q, float(row[t + "_" + col]))
                        dollars = float(row[t + "_cost_usd"])
                        strict = True
                    else:
                        filename = "traj.json" if t == "codegen" else key + ".traj.json"
                        obj = json.loads((root / "opus55" / e / t / key / filename).read_bytes())
                        events = obj["claude_json_events"]
                        final = [event for event in events if event["type"] == "result"]
                        check(
                            len({event["session_id"] for event in final}) == 1,
                            "expected one session",
                        )
                        usage = final[-1]["modelUsage"]
                        strict = set(usage) == {OPUS}
                        labels = {
                            event["message"]["model"]
                            for event in events
                            if event["type"] == "assistant"
                        }
                        check(labels == set(usage), "model-key disagreement")
                        dollars = (
                            sum(
                                4 * (x["inputTokens"] + x["cacheCreationInputTokens"])
                                + 0.2 * x["cacheReadInputTokens"]
                                + 20 * x["outputTokens"]
                                for x in usage.values()
                            )
                            / 1e6
                        )
                    data[model, t, key, e] = (q, dollars, strict)
    owners = {k: k.partition("__")[0].lower() for k in sizes}

    def development(k):
        h = sha256(("wp32-effort-owner-v1\0" + owners[k]).encode()).hexdigest()
        return int(h, 16) <= (2**256 - 1) // 3

    for name, item in results.items():
        section, model, t, cohort = name.split("/")
        levels = LEVELS if model == ASTRA else LEVELS[:3]
        keys = [
            k
            for k in sorted(sizes)
            if (section == "development") == development(k)
            and (cohort != "strict" or all(data[model, t, k, e][2] for e in levels))
        ]
        check(len(keys) == item["n"], "selected project count")
        choices = {k: ("medium" if sizes[k] > 40 * 1024 else "low") for k in keys}

        def margin(
            active,
            check_means=False,
            *,
            model=model,
            t=t,
            choices=choices,
            levels=levels,
            item=item,
        ):
            a = [data[model, t, k, choices[k]] for k in active]
            cost = fmean(x[1] for x in a)
            score = fmean(x[0] for x in a)
            c = [fmean(data[model, t, k, e][1] for k in active) for e in levels]
            q = [fmean(data[model, t, k, e][0] for k in active) for e in levels]
            if check_means:
                near(cost, item["dispatch"]["spend"])
                near(score, item["dispatch"]["score"])
                for e, spend, grade in zip(levels, c, q, strict=True):
                    near(spend, item["constants"][e]["bill"])
                    near(grade, item["constants"][e]["score"])
            return score - envelope(c, q, cost)

        near(margin(keys, True), item["dispatch"]["gap"])
        if section == "evaluation":
            g = [
                margin([k for k in keys if owners[k] != label])
                for label in {owners[k] for k in keys}
            ]
            near(min(g), item["stability"]["deletion_min"])
            near(max(g), item["stability"]["deletion_max"])
            check(
                sum(x > 0 for x in g) == item["stability"]["deletion_positive"], "owner sensitivity"
            )
    print("Independent raw score, charge, model, selection and owner-deletion recount passed.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path)
    args = p.parse_args()
    results = json.loads((HERE / "results.json").read_text())
    audit = json.loads((HERE / "audit.json").read_text())
    aggregate(results, audit)
    if args.raw:
        independent(args.raw, results)
