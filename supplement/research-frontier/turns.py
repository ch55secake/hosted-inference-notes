"""Separate reported calls from top-level step counts and subagent visibility."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from recount import DATA, HERE, average, extremes, read, run, sample, summarize


def project(raw, part):
    rows = read(DATA / (part + ".jsonl"))
    meta = read(DATA / (part + "-sessions.jsonl"))
    out = []
    for uid, job in rows.items():
        model = job["model_name"]
        buf = (raw / "atif" / part / model / (uid + ".json")).read_bytes()
        assert meta[uid]["sha256"] == hashlib.sha256(buf).hexdigest()
        t = json.loads(buf)
        ids = set()
        c = Counter()
        for step in t["steps"]:
            if step["source"] != "agent":
                assert step.get("llm_call_count") in (None, 0)
                continue
            c["agent"] += 1
            assert step.get("llm_call_count") == 1
            e = step.get("extra") or {}
            if job["agent_name"] == "codex":
                if e.get("api_call_id"):
                    ids.add(e["api_call_id"])
                    c["tagged"] += 1
            else:
                c["side_true"] += e.get("is_sidechain") is True
                c["side_unknown"] += type(e.get("is_sidechain")) is not bool
                c["agent_id"] += bool(e.get("agent_id"))
                c["either"] += bool(e.get("agent_id") or e.get("is_sidechain"))
            for tool in step.get("tool_calls") or []:
                if tool["function_name"] in (
                    "spawn_agent",
                    "Agent",
                    "Task",
                    "delegate",
                ):
                    c["delegate"] += 1
        assert c["agent"] == meta[uid]["agent"]["n"]
        out.append(
            {
                "id": uid,
                "calls": c["agent"],
                "tagged": c["tagged"],
                "distinct": len(ids),
                "sidechain": c["side_true"],
                "nonbool": c["side_unknown"],
                "agent_id": c["agent_id"],
                "either": c["either"],
                "delegation_markers": c["delegate"],
                "embedded": len(t.get("subagent_trajectories") or []),
            }
        )
    return "".join(
        json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in out
    )


def inspect(part):
    obs = read(HERE / f"turns-{part}.jsonl")
    groups = list(sample(part).values())
    assert len(obs) == 15 * len(groups)
    results = {}
    for model in "SOA":
        rows = [q for g in groups for q in g[model]]
        num = Counter()
        for v in rows:
            row = obs[v["id"]]
            assert row["calls"] == v["calls"]
            assert (
                0
                <= max(row["sidechain"], row["agent_id"])
                <= row["either"]
                <= row["calls"]
            )
            assert 0 <= row["distinct"] <= row["tagged"] <= row["calls"]
            if model == "A":
                num["all_identifiers_distinct"] += row["distinct"] == row["calls"]
            num["sessions_with_either"] += row["either"] > 0
            num["sessions_with_marker"] += row["delegation_markers"] > 0
            num.update({k: v for k, v in row.items() if k != "id"})
        results[model] = dict(num)

    def comparison(gs):
        a, b = (summarize([run(g, k) for g in gs]) for k in ("AS", "SA"))
        assert a["wins"] == b["wins"]
        # Extra nonnegative unrecorded Astra calls can reduce SA-AS by at
        # most their mean count. Equality is possible on p_S=1 tasks.
        gap = b["calls"] - a["calls"]
        p = average(run(g, "S")["wins"] for g in gs)
        scale = average(run(g, "A")["calls"] * run(g, "S")["wins"] for g in gs)
        assert any(run(g, "S")["wins"] == 1 for g in gs)
        return {
            "AS": a["calls"],
            "SA": b["calls"],
            "n": len(gs),
            "pct": 100 * gap / b["calls"],
            "least_extra": gap,
            "uniform_extra": gap / p,
            "proportional_extra": gap / scale,
            "pairing": extremes(gs, "A", "S", "calls"),
        }

    results["complete"] = comparison(groups)
    for g in groups:
        for r in g["S"]:
            row = obs[r["id"]]
            r["calls"] -= row["either"]
    results["exclude_sonnet_side"] = comparison(groups)
    # Separate sensitivity for publication-level retry flags only.
    clean = [
        {k: [v for v in g[k] if v["clean"]] for k in "AS"}
        for g in sample(part).values()
    ]
    results["exclude_retries"] = comparison([g for g in clean if g["A"] and g["S"]])
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", type=Path)
    cli.add_argument("--part", choices=("dev", "test"))
    args = cli.parse_args()
    if not __debug__:
        cli.error("Enable assertions")
    if args.raw:
        if not args.part:
            cli.error("Provide --part with --raw")
        print(project(args.raw, args.part), end="")
    else:
        print(
            json.dumps(
                {s: inspect(s) for s in ("dev", "test")},
                sort_keys=True,
                indent=2,
                default=float,
            )
        )
