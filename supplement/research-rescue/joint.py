# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "pyarrow==22.0.0",
#   "numpy==2.5.5",
#   "tree-sitter==0.25.2",
#   "tree-sitter-bash==0.25.1",
# ]
# ///
"""Post hoc refinement of Terra replay bounds for Single and Split.

The original plan bounds calls and losses separately. An uncertain case
can lose a pass only if it skips the rest of the recorded interaction.
Compute an outer interval on the resulting relative call and price gain.
"""

import json
import sys
from math import isclose
from pathlib import Path

from guard import TerminalMacro
from split_transfer import POLICIES, account, iter_rows, stream_events


def bounds(c, p, s, tails, u, f):
    # Sort only tails with an original passing grade and a possible change.
    # After k losses the saving must include at least k of these tails.
    ordered = sorted(tails)
    assert min(c, p, p - len(ordered)) > 0 and s + u <= c
    candidates = []
    removed = s
    for k in range(len(ordered) + 1):
        candidates.append(100 * (1 - (c - removed) * p / (c * (p - k))))
        if k < len(ordered):
            removed += ordered[k]
    upper = 100 * (1 - (c - s - u) * p / (c * (p + f)))
    lower = min(candidates)
    assert lower <= upper
    return {
        "sorted_positive_tails": ordered,
        "additional_saving_cap": u,
        "worst_losses": candidates.index(lower),
        "lower_pct": round(lower, 9),
        "upper_pct": round(upper, 9),
    }


def single(root):
    with (
        (root / "held-trace.jsonl").open() as source,
        (root / "held-scores.jsonl").open() as scores,
    ):
        for a, b in zip(source, scores, strict=True):
            row, metrics = json.loads(a), json.loads(b)
            if row["n"] == 378 or row["m"] != "T":
                continue
            assert (metrics["n"], metrics["run"], metrics["model"]) == (
                row["n"],
                row["r"],
                "T",
            )
            yield metrics, row["turns"]


def split(root):
    for n, rec in iter_rows(root, "held"):
        metrics = account(n, rec)
        history = json.loads(rec["messages"] or "[]")
        users = [
            i
            for i, v in enumerate(history)
            if v.get("role") == "user"
            and not (v.get("extra") or {}).get("interrupt_type")
        ]
        turns = (
            [e for e in stream_events(history) if e["j"] > users[2]]
            if len(users) == 3
            else []
        )
        yield metrics, turns


def units(t):
    """Repriced Terra cost in tenths of a microdollar."""
    assert not t.get("missing_usage")
    return 20 * (t["i"] - t["h"]) + 2 * t["h"] + 120 * t["o"]


def summarize(rows, expected):
    records = list(rows)
    assert len(records) == expected["b"]["runs"] == 1677
    out = {}
    for policy in POLICIES:
        unknown = []
        for metrics, turns in records:
            y = metrics["b"]["passed"]
            score = metrics[policy]
            assert not score.get("changed") and not score.get("unverified")
            uncertain = score.get("unknown") or score.get("same_uncertain")
            if not uncertain and not score["acted"]:
                continue
            guard = TerminalMacro(policy, delegated=True)
            j = next(i for i, t in enumerate(turns) if guard.observe(t))
            suffix = turns[j + 1 :]
            value = sum(units(t) for t in suffix)
            if score["acted"]:
                assert (
                    not uncertain
                    and len(suffix) == score["calls"]
                    and not score["lost"]
                )
                assert isclose(value / 1e7, score["reprice"], abs_tol=1e-9)
                continue
            assert score["calls"] == 0 and score["lost"] == int(
                y and score.get("unknown", 0)
            )
            unknown.append(
                (
                    score["lost"],
                    int(not y and score.get("unknown", 0)),
                    len(suffix),
                    value,
                )
            )
        b = expected["b"]
        p = b["passed"]
        arm = expected["policies"][policy]
        count = arm["counts"]
        f = sum(x[1] for x in unknown)
        assert sum(x[0] for x in unknown) == count["lost"]
        assert len(unknown) == count.get("unknown", 0) + count.get("same_uncertain", 0)
        result = {"unresolved": len(unknown), "possible_additional_passes": f}
        for name, field, j in [
            ("calls", "calls", 2),
            ("tenths_microdollar", "reprice", 3),
        ]:
            unit = 1 if field == "calls" else 10**7
            effect = bounds(
                round(unit * b[field]),
                p,
                round(unit * count[field]),
                [x[j] for x in unknown if x[0]],
                sum(x[j] for x in unknown),
                f,
            )
            old = arm[
                "calls_per_pass_pct" if field == "calls" else "price_per_pass_pct"
            ]
            assert effect["lower_pct"] >= old - 1e-8
            result[name] = effect
        out[policy] = result
    return out


def main(root):
    base = Path(__file__).resolve().parent
    one = json.loads((base / "heldout.json").read_text())["models"]["T"]
    three = json.loads((base / "split-heldout.json").read_text())
    return {
        "Single": summarize(single(root), one),
        "Split": summarize(split(root), three),
    }


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), sort_keys=True, indent=2))
