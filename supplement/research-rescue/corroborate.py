# /// script
# requires-python = ">=3.11"
# dependencies = ["pyarrow==22.0.0"]
# ///
"""Post-freeze checks. Rejoin raw Terra commands to immutable patch digests and
check announcement counts without using score.py or the shell classifier.
"""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, quantiles

import pyarrow.parquet as pq

from fetch import valid
from guard import SUBMIT, TerminalMacro, approved, declared


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def raw_events(messages):
    responded = {
        m["call_id"]: m["extra"]
        for m in messages
        if m.get("type") == "function_call_output"
    }
    assert len(responded) == sum(
        m.get("type") == "function_call_output" for m in messages
    )
    for msg in messages:
        extra = msg.get("extra", {})
        if extra.get("interrupt_type"):
            yield {
                "cmds": [],
                "error": extra["interrupt_type"] == "FormatError"
                and "No tool calls found in the response" in str(msg["content"]),
            }
        if not msg.get("usage"):
            continue
        actions = []
        for tool in msg["output"]:
            if tool.get("type") != "function_call":
                continue
            assert tool["name"] == "bash"
            command = json.loads(tool["arguments"])["command"]
            result = responded.get(tool["call_id"], {})
            actions.append(
                {
                    "cmd": command,
                    "rc": result.get("returncode"),
                    "raw": result.get("raw_output"),
                    "end": result.get("timestamp"),
                }
            )
        yield {"cmds": actions, "received": extra.get("timestamp")}


def check_terra(base):
    rows = Counter()
    deltas = []
    all_ranks = defaultdict(list)
    terminal_errors = Counter()
    for run in range(1, 4):
        file = base / f"terra-run{run}.parquet"
        assert valid(file)
        ids = (
            pq.read_table(file, columns=["instance_id"])
            .column("instance_id")
            .to_pylist()
        )
        ranks = {
            v: i + 1
            for i, v in enumerate(sorted(ids, key=lambda k: digest("rescue-v1/" + k)))
        }
        for batch in pq.ParquetFile(file).iter_batches(8):
            for rec in batch.to_pylist():
                n = ranks[rec["instance_id"]]
                if n <= 140 or n == 378:
                    continue
                patch = rec["submission"]
                y = int(rec["reward"] == 1)
                history = json.loads(rec["messages"])
                events = list(raw_events(history))
                assert len(events) == rec["api_calls"]
                rows["attempts"] += 1
                rows["passes"] += y
                rows["calls"] += len(events)
                exit_record = history[-1]
                assert exit_record["role"] == "exit"
                submitted = exit_record["extra"]["prompt_records"][0]
                digest_ok = submitted["submitted_patch_sha256"] == digest(patch)
                assert digest_ok == (exit_record["content"] == patch)
                rows["hash_mismatch"] += not digest_ok
                last = events[-1]["cmds"]
                assert len(last) == 1 and last[0]["cmd"] == SUBMIT
                rows["exact_command"] += 1
                macro = TerminalMacro("preview", delegated=True)
                preview_savings = lost = 0
                for i, event in enumerate(events):
                    if not macro.observe(event):
                        continue
                    direct = (
                        all(t.get("error") for t in events[i + 1 : -1]) and digest_ok
                    )
                    if direct and macro.finish(patch):
                        assert patch in event["cmds"][0]["raw"]
                        assert submitted["submitted_patch_bytes"] == len(patch.encode())
                        assert submitted["cumulative_patch_sha256"] == digest(patch)
                        assert exit_record["extra"]["submission"] == patch
                        rows["credited"] += 1
                        rows["credited_passes"] += y
                        preview_savings = len(events) - i - 1
                        terminal_errors[preview_savings - 1] += 1
                        deltas.append(events[-1]["received"] - event["cmds"][0]["end"])
                    elif not direct and macro.candidate != patch:
                        lost = y
                        rows["unknown"] += 1
                    else:
                        rows["declined_or_same"] += 1
                    break
                rows["saved"] += preview_savings
                rows["lost"] += lost
                all_ranks[n].append((len(events), y, preview_savings, lost))
    hist = Counter(tuple(map(sum, zip(*v))) for v in all_ranks.values())
    assert all(len(v) == 3 for v in all_ranks.values())
    return {
        "terra": rows,
        "terminal_errors": terminal_errors,
        "elapsed_seconds": {
            "n": len(deltas),
            "total": round(sum(deltas), 4),
            "median": round(median(deltas), 4),
            "p95": round(quantiles(deltas, n=20, method="inclusive")[-1], 4),
            "negative": sum(d < 0 for d in deltas),
        },
        "issue_frequency": [[count, *v] for v, count in sorted(hist.items())],
    }


def duplicates_and_retries(base):
    all_patches = defaultdict(list)
    retry = defaultdict(Counter)
    details = Counter()
    examples = []
    with (
        (base / "held-trace.jsonl").open() as source,
        (base / "held-scores.jsonl").open() as scores,
    ):
        for a, b in zip(source, scores, strict=True):
            row, metrics = json.loads(a), json.loads(b)
            n, m, run = row["n"], row["m"], row["r"]
            assert (n, m, run) == (metrics["n"], metrics["model"], metrics["run"])
            if n == 378:
                continue
            if row["txt"] and not row["missing_reward"]:
                all_patches[n, digest(row["txt"])].append(
                    (m, row["y"], metrics["on_error"]["acted"])
                )
            ts = row["turns"]
            if metrics["on_error"]["acted"]:
                start = len(ts) - metrics["on_error"]["calls"]
                assert ts[start - 1].get("format_error")
                assert all(t.get("format_error") for t in ts[start:-1])
                assert len(ts[-1]["cmds"]) == 1 and ts[-1]["cmds"][0]["cmd"] == SUBMIT
                assert row["exit_ok"] and row["hash_ok"] is not False
                assert len(ts[start - 2]["cmds"]) == len(ts[start - 3]["cmds"]) == 1
                raw = ts[start - 2]["cmds"][0]["raw"]
                paths = declared(ts[start - 3]["cmds"][0]["cmd"])
                assert approved(paths, row["txt"])
                assert all(
                    ("--- a/" + path in raw and "+++ b/" + path in raw)
                    for path in paths
                )
                retry[m]["acted"] += 1
                retry[m]["saved"] += len(ts) - start
                retry[m]["passed"] += row["y"]
            if m == "T" and row["hash_ok"] is False:
                assert (
                    not metrics["preview"]["acted"]
                    and not metrics["preflight"]["acted"]
                )
                assert not row["y"]
            if m == "T" and metrics["preflight"].get("declined"):
                text = row["txt"] or ""
                details["new_header"] += "--- /dev/null\n" in text
                details["deleted_header"] += "+++ /dev/null\n" in text
            if m == "T" and (
                metrics["preview"]["lost"] or (n, run) in ((362, 1), (397, 2))
            ):
                policy = TerminalMacro("preview", delegated=True)
                i = next(i for i, event in enumerate(ts) if policy.observe(event))
                examples.append(
                    {
                        "rank": n,
                        "repetition": run,
                        "attempt_calls": len(ts),
                        "after_display": len(ts) - i - 1,
                        "reward": row["y"],
                        "candidate_bytes": len(policy.candidate.encode()),
                        "submitted_bytes": len(row["txt"].encode()),
                        "subsequent_input": sum(t["i"] for t in ts[i + 1 :]),
                        "subsequent_output": sum(t["o"] for t in ts[i + 1 :]),
                    }
                )
            if m == "T" and metrics["preflight"]["acted"]:
                start = len(ts) - metrics["preflight"]["calls"]
                calls = [a for t in ts[start:-1] for a in t["cmds"]]
                details["nonzero"] += sum(c.get("rc") not in (None, 0) for c in calls)
                details["nonzero_git_apply"] += sum(
                    c.get("rc") not in (None, 0) and "git apply" in c["cmd"]
                    for c in calls
                )
                details["full_display"] += any(
                    row["txt"] in (c.get("raw") or "") for c in calls
                )
                details["first_full_display"] += bool(calls) and row["txt"] in (
                    calls[0].get("raw") or ""
                )
    repeated = Counter()
    for group in all_patches.values():
        terra = [y for m, y, _ in group if m == "T"]
        repeated["terra_multiple"] += len(terra) > 1
        repeated["terra_conflict"] += len(set(terra)) > 1
        repeated["multiple"] += len(group) > 1
        if len({y for m, y, _ in group}) > 1:
            repeated["conflict"] += 1
            repeated["positive_terra_in_conflict"] += sum(terra)
            repeated["retry_in_conflict"] += sum(
                retry_status for _, _, retry_status in group
            )
    return {
        "repeated": repeated,
        "retry": retry,
        "terra_preflight": details,
        "examples": examples,
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    print(
        json.dumps(
            {**check_terra(root), **duplicates_and_retries(root)},
            indent=2,
            sort_keys=True,
        )
    )
