# /// script
# requires-python = ">=3.11"
# dependencies = ["tree-sitter==0.25.2","tree-sitter-bash==0.25.1"]
# ///
"""Bound the effect of terminal macros on fixed archived runs.

No model, shell, generated code or benchmark tests are called. The online
functions only observe past turns and a local immutable artifact. A scorer
uses later actions to recover the earlier snapshot where identifiable.
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

from audit import exact_submit, snapshot_after, terminal
from guard import CREATE, TerminalMacro, approved, declared

# Repricing scenarios in USD per million tokens, inferred on development
# from the release ledger. These are not claims about current endpoint prices.
RATES = {
    "T": (2, 0.2, 12),
    "L": (0.2, 0.02, 1.2),
    "M": (0.75, 0.075, 4.5),
    "G": (0.75, 0.075, 3.75),
}
POLICIES = ["preflight", "preview", "inspected", "plain", "bare", "on_error"]


def price(m, row):
    input_price, hit, output = RATES[m]
    i, h, o = [row[x] or 0 for x in "iho"]
    return (input_price * (i - h) + hit * h + output * o) / 1e6


def writer(turns, bare=False):
    """Online, stop at the first matching declaration. Only one arm per run."""
    for j, t in enumerate(turns):
        if len(t["cmds"]) != 1:
            continue
        act = t["cmds"][0]
        if act.get("rc") != 0:
            continue
        if bare and CREATE.fullmatch(act["cmd"].strip()):
            return j, True
        if manifest := declared(act["cmd"]):
            return j, manifest
    return None, None


def check(turn):
    """The model chose to inspect this artifact and its tool succeeded."""
    if len(turn["cmds"]) != 1:
        return None
    act = turn["cmds"][0]
    if (
        act.get("rc") != 0
        or "patch.txt" not in act["cmd"]
        or "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in act["cmd"]
    ):
        return None
    return act.get("raw") or ""


def simulate(row, policy):
    """Return identification state, number of calls retained, pessimistic loss.

    A fallback preserves the original trajectory, including any failed calls.
    For an uncertain decision, no credit for costs and full possible lost
    reward. The preview rule needs no inference about intervening shell effects.
    """
    ts = row["turns"]
    no = ("not_armed", len(ts), 0)
    if not row["contract"]:
        return no
    if policy in ("preflight", "preview"):
        # Delegation is the intervention under study, never inferred as
        # permission granted by the original harness or its operator.
        macro = TerminalMacro(policy, delegated=True)
        for j, turn in enumerate(ts):
            if macro.observe(turn):
                break
        else:
            return no
        if policy == "preflight":
            artifact, proof = snapshot_after(row, j)
            if artifact is None:
                return "unknown", len(ts), row["y"]
            if macro.finish(artifact) is None:
                return "declined", len(ts), 0
            if artifact != row["txt"]:
                return "changed", j + 1, row["y"]
            return proof, j + 1, 0
    else:
        j, paths = writer(ts, bare=policy == "bare")
        if j is None:
            return no
        if policy in ("plain", "bare"):
            artifact, proof = snapshot_after(row, j)
            if artifact is None:
                return "unknown", len(ts), row["y"]
            if not artifact:
                return "declined", len(ts), 0
            if artifact != row["txt"]:
                return "changed", j + 1, row["y"]
            return proof, j + 1, 0
        if j + 1 >= len(ts) or (raw := check(ts[j + 1])) is None:
            return no
        j += 1
        if policy == "on_error":
            if j + 1 >= len(ts) or not ts[j + 1].get("format_error"):
                return no
            j += 1
        if not all("--- a/" + p in raw and "+++ b/" + p in raw for p in paths):
            return no
    # Later messages establish whether the activation can be certified.
    # They cannot affect when the online rule offers to activate.
    direct = (
        j + 1 < len(ts)
        and terminal(row)
        and all(t.get("format_error") for t in ts[j + 1 : -1])
    )
    if not direct:
        if policy == "preview" and macro.candidate == row["txt"]:
            return "same_uncertain", len(ts), 0
        return "unknown", len(ts), row["y"]
    if policy == "preview":
        if macro.finish(row["txt"]) is None:
            return "declined", len(ts), 0
    elif not approved(paths, row["txt"]):
        return "declined", len(ts), 0
    return "immediate", j + 1, 0


def unpriced_format(t):
    return (
        t.get("format_error", False) and t["c"] is None and not t.get("missing_usage")
    )


def account(row):
    ts = row["turns"]
    m = row["m"]
    all_cost = price(m, row)
    if row["k"] is None:
        # One M row lacks a count. Charge the issue step limit and a
        # separate high-cost sensitivity rather than discard the failed row.
        assert row["y"] == 0 and not ts
        all_cost = 10.0
    present_cost = row["c"] if row["c"] is not None else all_cost
    n = row["k"] if row["k"] is not None else 250
    unknowns = sum(t.get("missing_usage", False) for t in ts)
    s = {
        "runs": 1,
        "calls": n,
        "passed": row["y"],
        "cost": present_cost,
        "reprice": all_cost,
        "submitted": int(row["exit"] == "Submitted"),
        "matched": int(terminal(row)) if ts else 0,
        "prompt": int(row["contract"]),
        "missing_reward": int(row["missing_reward"]),
        "missing_cost": int(row["c"] is None),
        "missing_calls": int(row["k"] is None),
        "missing_usage": unknowns,
        "unmatched_calls": int(len(ts) != n),
        "incomplete": int(not row["complete"]),
        "sha": int(bool(row["hash_ok"])),
        "bad_sha": int(row["hash_ok"] is False),
        "failed": int(row["status"] != "successful"),
        "input": row["i"] or 0,
        "cache": row["h"] or 0,
        "output": row["o"] or 0,
        "format_errors": sum(t.get("format_error", False) for t in ts),
        "visible_cost_gap": abs(row["visible_cost"] - present_cost),
        "hidden_cost": sum(price(m, t) for t in ts if unpriced_format(t)),
        "hidden_input": sum(t["i"] for t in ts if unpriced_format(t)),
        "hidden_output": sum(t["o"] for t in ts if unpriced_format(t)),
    }
    s["format_then_submit"] = sum(
        t.get("format_error", False) and exact_submit(ts[j + 1])
        for j, t in enumerate(ts[:-1])
    )
    s["format_after_patch"] = sum(
        t.get("format_error", False)
        and any("patch.txt" in a["cmd"] for p in ts[:j] for a in p["cmds"])
        for j, t in enumerate(ts)
    )
    # Hindsight terminal baseline: an exact submit plus any contiguous
    # non-action errors immediately before it. This is a ceiling on replacing
    # just that dispatch, not an implementable online classifier.
    if s["matched"]:
        s["last_input"] = ts[-1]["i"]
        s["last_cached"] = ts[-1]["h"]
        s["last_output"] = ts[-1]["o"]
        s["last_cost"] = ts[-1]["c"] or 0
        s["last_cold"] = int(not ts[-1]["h"])
        start = len(ts) - 1
        while start and ts[start - 1].get("format_error"):
            start -= 1
        s["oracle_calls"] = len(ts) - start
        s["oracle_reprice"] = sum(price(m, t) for t in ts[start:])
        s["oracle_cost"] = sum(t["c"] or 0 for t in ts[start:])
    policies = {}
    for name in POLICIES:
        state, start, lost = simulate(row, name)
        if len(ts) != n and start < len(ts):
            # Keep the discrepancy as an unresolved action.
            state, start, lost = "unknown", len(ts), row["y"]
        suffix = ts[start:]
        calls = [a["cmd"] for t in suffix for a in t["cmds"]]
        k = len(suffix)
        assert 0 <= k <= n and lost <= row["y"]
        assert all(t["c"] is None or t["c"] >= 0 for t in suffix)
        used_cost = sum(t["c"] or 0 for t in suffix)
        reprice = sum(price(m, t) for t in suffix)
        if used_cost > present_cost + 1e-6 or reprice > all_cost + 1e-6:
            raise ValueError("cost ledger inconsistent")
        policies[name] = dict(
            calls=k,
            lost=lost,
            acted=int(k > 0),
            tests=sum(
                bool(
                    re.search(
                        r"\b(pytest|unittest|go test|npm test|cargo test|make test|yarn test|jest|eslint)\b",
                        c,
                    )
                )
                for c in calls
            ),
            checks=int(
                any("git apply --" in c or "git diff --check" in c for c in calls)
            ),
            read_errors=sum(
                a.get("rc") not in (None, 0)
                for t in suffix
                if not exact_submit(t)
                for a in t["cmds"]
            ),
            cost=used_cost,
            reprice=reprice,
            input=sum(t["i"] for t in suffix),
            cache=sum(t["h"] for t in suffix),
            output=sum(t["o"] for t in suffix),
            format_errors=sum(t.get("format_error", False) for t in suffix),
            hidden_cost=sum(price(m, t) for t in suffix if unpriced_format(t)),
            tools=len(calls),
            confirmed_passes=int(k > 0 and row["y"] and not lost),
            gross_successful=int(k > 0 and row["y"]),
            fallback_overhead=int(state in ("unknown", "declined", "same_uncertain")),
            **{state: 1},
        )
    return dict(b=s, **policies)


def detail(row):
    m = row["m"]
    out = account(row)
    out.update(n=row["n"], repo=row["repo"], run=row["r"], model=m)
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1])
    split = sys.argv[2]
    manifest = Counter()
    with (
        (root / f"{split}-trace.jsonl").open() as source,
        (root / f"{split}-scores.jsonl").open("w") as target,
    ):
        for line in source:
            row = json.loads(line)
            manifest[row["m"]] += 1
            target.write(json.dumps(detail(row), separators=(",", ":")) + "\n")
    assert set(manifest) == set(RATES) and set(manifest.values()) == {
        420 if split == "dev" else 1680
    }
