"""Derive paper tables and check two estimates of the external comparison."""

import argparse
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRANSFER = HERE.parent / "research-transfer"


def load(name, folder=HERE):
    return json.loads((folder / (name + ".json")).read_text())


def row(*cells):
    return " & ".join(cells) + r" \\"


def tables():
    full = load("recount-test")
    base = full["submitted"]["rows"]
    test = load("results-test")
    names = load("names")
    main = load("ceilings")
    z = load("summary", TRANSFER)
    az = load("timing", TRANSFER)
    out = {}

    def identity(split, k):
        value = names[split][k]
        a = value["classification"]
        assert sum(a[j] for j in ("unknown", "absent", "version")) == 0
        return row(
            "Dev." if split == "dev" else "Test",
            k,
            str(value["trials"]),
            str(a["consistent"]),
            str(a["other"]),
            str(a["mixed"]),
            f"{sum(value['steps'].values()):,}",
        )

    out["labels"] = [identity(part, k) for part in ("dev", "test") for k in "SOA"]

    def strategy(k):
        v = base[k]
        cost, per = (
            ("--", "--")
            if v["spend"] is None
            else (f"{v['spend']:.2f}", f"{v['spend_per_pass']:.2f}")
        )
        return row(
            k,
            f"{v['wins'] * 100:.2f}",
            f"{v['attempts']:.3f}",
            cost,
            per,
            f"{v['calls']:.2f}",
            f"{v['execution'] / 60:.2f}",
            f"{v['output'] / 1000:.1f}",
        )

    out["primary"] = [strategy(k) for k in ["S", "O", "SS", "OO", "OS", "SO", "A", "AA", "AS", "SA", "AO", "OA"]]
    out["extra"] = [
        strategy(k) for k in ["SSS", "SSSS", "SSSSS", "OOO", "SSO", "SOS", "OSS", "SOO", "OSO", "OOS"]
    ]

    def sensitivity(k, name):
        sub = full[k]
        price = sub["rows"]
        a, b = (sub["matching"][v]["pct"] for v in ("minimum", "maximum"))
        pct = sub["saving_pct"]
        if k in test:
            lo, hi = test[k]["paired"]["spend"]["ci95"]
            ci = f"{lo:.2f}--{hi:.2f}"
        else:
            ci = "--"
        return row(
            name,
            str(sub["tasks"]),
            f"{price['SO']['wins'] * 100:.2f}",
            f"{price['SO']['spend_per_pass']:.2f}",
            f"{price['OS']['spend_per_pass']:.2f}",
            f"{pct:.2f}",
            ci,
            f"{a:.2f}--{b:.2f}",
        )

    out["sensitivity"] = [
        sensitivity(k, name)
        for k, name in (
            ("submitted", "Jobs"),
            ("header", "Header"),
            ("consistent", "All labels"),
            ("no_retry", "No retry"),
        )
    ]

    def bound(k, label):
        u = main[k]
        v = u["percent"]
        high = u["all_pairings_percent"]["oracle"][1]
        low = u["all_pairings_percent"]["oracle"][0]
        assert v["task_oracle_ceiling"] <= v["pair_oracle_ceiling"] + 1e-10
        return row(
            label,
            *[
                f"{v[field]:.2f}"
                for field in (
                    "both_failed_share",
                    "saved",
                    "task_oracle_ceiling",
                    "pair_oracle_ceiling",
                )
            ],
            f"{low:.2f}--{high:.2f}",
        )

    out["ceilings"] = [
        bound(k, n)
        for k, n in (
            ("claude", "T, SO, spend"),
            ("strict_claude", "T, SO, strict"),
            ("zero2repo", "Z, SO, spend"),
            ("calls", "T, AS, calls"),
            ("timing", "T, AS, seconds"),
            ("zero2repo_timing", "Z, AS, seconds"),
        )
    ]

    def zero(k):
        obj = az if "A" in k else z
        u = obj["reward"][k]
        a = obj["submitted"][k]
        return row(
            k,
            f"{u['pass_fraction'] * 100:.2f}",
            f"{u['mean_attempts']:.3f}",
            f"{u['mean_usd']:.2f}" if "A" not in k else "--",
            f"{u['usd_per_success']:.2f}" if "A" not in k else "--",
            f"{u['mean_solve_seconds']:.1f}",
            f"{a['pass_fraction'] * 100:.2f}",
            f"{a['mean_solve_seconds']:.1f}",
        )

    out["transfer"] = [zero(k) for k in ["S", "O", "SS", "OO", "SO", "OS", "A", "AA", "AS", "SA"]]

    def contrast(k, label):
        u = full["submitted"]["intervals"][k]
        lo, hi = u["ci95"]
        return row(label, *["$" + f"{v:.2f}" + "$" for v in (u["value"], lo, hi)])

    out["checks"] = [
        contrast(k, label)
        for k, label in (
            ("SO_OS_spend", "SO versus OS, spend"),
            ("SO_OS_calls", "SO versus OS, calls"),
            ("AS_SA_calls", "AS versus SA, calls"),
            ("AS_SA_execution", "AS versus SA, seconds"),
            ("AS_SA_whole", "AS versus SA, whole trial"),
            ("AS_SA_output", "AS versus SA, output"),
        )
    ]
    # The transfer directory carries a separate estimator using integer totals.
    independent = load("transfer-bounds")
    for k, v in independent.items():
        name = {
            "spend": "mean_usd",
            "long": "mean_long_usd",
            "execution": "mean_solve_seconds",
            "output": "mean_output_tokens",
        }[k]
        for flag, tag in (("verified", "reward"), ("submission", "submitted")):
            for order in ("SO", "OS"):
                assert math.isclose(v[flag][order]["mean"], z[tag][order][name])
                assert math.isclose(
                    v[flag][order]["wins"], z[tag][order]["pass_fraction"]
                )
    for tag, order in (("candidate_first", "AS"), ("reference_first", "SA")):
        assert math.isclose(
            main["zero2repo_timing"]["mean_amount"][tag],
            az["reward"][order]["mean_solve_seconds"],
        )
    return {k: "\n".join(v) for k, v in out.items()}


def check(source):
    body = source.read_text()
    for name, block in tables().items():
        assert body.count(block) == 1, name
    assert "Working paper 30" in body
    assert body.strip().endswith(r"\end{document}")
    print("Verified seven tables, both transfer orders and the two stopping rules.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--paper", type=Path)
    args = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    if args.paper:
        check(args.paper)
    else:
        for k, v in tables().items():
            print(k, v, sep="\n")
