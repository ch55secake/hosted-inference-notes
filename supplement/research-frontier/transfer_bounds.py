"""Recount Zero2Repo under arbitrary pairing using a local fixed projection."""

import argparse
import hashlib
import json
from pathlib import Path

from recount import HERE, F, average, extremes

DIGEST = "acee0ebecb5d8179e898de63c370189f4b437abf2071a7a2bed3c9c6ca327ff6"


def extract(path):
    buf = path.read_bytes()
    assert hashlib.sha256(buf).hexdigest() == DIGEST
    ids = (HERE.parent / "research-transfer" / "cases.txt").read_text().splitlines()
    case = {k: {"S": [], "O": []} for k in ids}
    assert len(case) == 50
    for x in map(json.loads, buf.splitlines()):
        system = x["code"]
        v = case[x["case"]][system]
        assert x["attempt"] == len(v) + 1 and x["reward"] in (0, 1)
        price = 2000 if system == "S" else 4000
        read = x["cache_read_tokens"]
        new = x["input_tokens"]
        gen = x["output_tokens"]
        w = x["cache_write_tokens"]
        assert read + new + gen + w == x["total_tokens"]
        base = price * (new + 5 * gen) + read * (price // 20)
        assert (
            base + price * 5 * w // 4 == x["spend"]
            and base + price * 2 * w == x["long"]
        )
        v.append(
            {
                "pass_": x["reward"],
                "spend": F(x["spend"], 10**9),
                "long": F(x["long"], 10**9),
                "execution": F(x["solve_seconds_decimal"]),
                "output": gen,
                "submitted": int(x["submitted"]),
            }
        )
    assert all(len(x) == 3 for g in case.values() for x in g.values())
    return list(case.values())


def timing(path):
    buf = path.read_bytes()
    assert (
        hashlib.sha256(buf).hexdigest()
        == "f850ece58804dc7838df09d1caf132942426d9a7d56bbed38cb39ea8089b07ff"
    )
    ids = (HERE.parent / "research-transfer" / "cases.txt").read_text().splitlines()
    cases = {k: {"S": [], "A": []} for k in ids}
    for x in map(json.loads, buf.splitlines()):
        system = x["code"]
        v = cases[x["case"]][system]
        assert x["attempt"] == len(v) + 1 and x["reward"] in (0, 1)
        assert x["model"] == {"S": "claude-sonnet-5-5", "A": "gpt-6.3-astra"}[system]
        v.append({"pass_": x["reward"], "execution": F(x["solve_seconds_decimal"])})
    assert len(cases) == 50 and all(
        len(v) == 3 for g in cases.values() for v in g.values()
    )
    return list(cases.values())


def analyze(path):
    gs = extract(path)
    out = {}
    for k in ("spend", "long", "execution", "output"):
        summary = extremes(gs, metric=k)
        for flag in ("pass_", "submitted"):
            result = {}
            for order in ("SO", "OS"):
                x, y = order
                cost = []
                win = []
                for g in gs:
                    pa = average(s[flag] for s in g[x])
                    cost.append(
                        average(s[k] for s in g[x])
                        + (1 - pa) * average(s[k] for s in g[y])
                    )
                    win.append(
                        average(s["pass_"] * s[flag] for s in g[x])
                        + (1 - pa) * average(s["pass_"] for s in g[y])
                    )
                result[order] = {
                    "mean": average(cost),
                    "wins": average(win),
                    "per_pass": sum(cost) / sum(win),
                }
            result["saving_pct"] = 100 * (
                1 - result["SO"]["per_pass"] / result["OS"]["per_pass"]
            )
            if flag == "pass_":
                assert (
                    summary["minimum"]["pct"]
                    <= result["saving_pct"]
                    <= summary["maximum"]["pct"]
                )
                assert result["SO"]["wins"] == result["OS"]["wins"]
            summary["verified" if flag == "pass_" else "submission"] = result
        out[k] = summary
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("selected", type=Path)
    if not __debug__:
        cli.error("Enable assertions")
    print(
        json.dumps(
            analyze(cli.parse_args().selected), sort_keys=True, indent=2, default=float
        )
    )
