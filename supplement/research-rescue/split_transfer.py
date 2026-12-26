# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "pyarrow==22.0.0",
#   "numpy==2.5.5",
#   "tree-sitter==0.25.2",
#   "tree-sitter-bash==0.25.1",
# ]
# ///
"""Final-turn replay of the fixed policies on three-prompt Terra trajectories.

Use the third issue prompt only, retain costs for all model calls in the
entire conversation, and require all recorded incremental and cumulative
artifact digests to match. No archive command or test is executed.
"""

import json
import sys
from hashlib import file_digest
from pathlib import Path

import pyarrow.parquet as pq

from corroborate import raw_events
from extract import KEY, digest, usage
from fetch import valid
from guard import SUBMIT, TerminalMacro
from report import REPS, SEED, rounded, summarize
from score import price, simulate
from split_fetch import MANIFEST

POLICIES = ("preview", "preflight")


def ids(file):
    table = pq.read_table(file, columns=["instance_id", "task_record_sha256"])
    pairs = {
        x: y
        for x, y in zip(
            table.column(0).to_pylist(), table.column(1).to_pylist(), strict=True
        )
    }
    assert len(pairs) == table.num_rows == 700
    return pairs


def iter_rows(root, subset):
    reference = root / "terra-run1.parquet"
    assert valid(reference)
    keys = ids(reference)
    ranks = {
        v: i + 1
        for i, v in enumerate(sorted(keys, key=lambda v: digest("rescue-v1/" + v)))
    }
    seen = set()
    prompt_ids = None
    for run in range(1, 4):
        file = root / "split_prompt" / f"terra-run{run}.parquet"
        with file.open("rb") as stream:
            assert file_digest(stream, "sha256").hexdigest() == MANIFEST[file.name]
        lookup = ids(file)
        assert keys.keys() == lookup.keys()
        if prompt_ids is None:
            prompt_ids = lookup
        assert lookup == prompt_ids
        for batch in pq.ParquetFile(file).iter_batches(5):
            for j, v in enumerate(batch.column("instance_id")):
                n = ranks[v.as_py()]
                if n == 378 or (n <= 140) != (subset == "dev"):
                    continue
                record = batch.slice(j, 1).to_pylist()[0]
                assert (
                    record["condition"] == "split_prompt" and record["model"] == "terra"
                )
                assert record["run"] == run and (n, run) not in seen
                seen.add((n, run))
                yield n, record
    wanted = set(range(1, 141)) if subset == "dev" else set(range(141, 701)) - {378}
    assert seen == {(n, r) for n in wanted for r in range(1, 4)}


def identity(rec, history):
    """Check all three incremental and cumulative artifacts independently."""
    if (
        not history
        or history[-1].get("role") != "exit"
        or rec["exit_status"] != "Submitted"
    ):
        return None
    entry = history[-1]
    extra = entry["extra"]
    records = extra.get("prompt_records") or []
    steps = extra.get("step_patches") or []
    combined = extra.get("sequential_patches") or []
    if not (len(records) == len(steps) == len(combined) == 3):
        return None
    if not (
        entry["content"] == extra["submission"] == combined[-1] == rec["submission"]
    ):
        return None
    for j, (report, delta, cumulative) in enumerate(
        zip(records, steps, combined, strict=True)
    ):
        if not (report["status"] == "submitted" and report["part_index"] == j):
            return None
        for field, text in [("submitted", delta), ("cumulative", cumulative)]:
            if not (
                isinstance(text, str)
                and report[field + "_patch_sha256"] == digest(text)
                and report[field + "_patch_bytes"] == len(text.encode())
            ):
                return None
    return steps[2]


def stream_events(history):
    errors = {}
    for msg in history:
        if msg.get("role") == "exit":
            for record in msg["extra"].get("prompt_records", []):
                for item in record.get("issue_phase", {}).get("usage_records", []):
                    j = item["message_index"]
                    assert j not in errors
                    errors[j] = item["usage"]
    ordered = []
    for j, msg in enumerate(history):
        if (msg.get("extra") or {}).get("interrupt_type"):
            assert msg.get("role") == "user" and not msg.get("usage")
            ordered.append((j, errors.pop(j, None)))
        elif msg.get("usage"):
            ordered.append((j, msg["usage"]))
    assert not errors
    for item, (j, data) in zip(raw_events(history), ordered, strict=True):
        measured = usage(data) if data else {"i": 0, "h": 0, "o": 0}
        yield dict(
            cmds=item["cmds"],
            j=j,
            format_error=bool(item.get("error")),
            missing_usage=data is None,
            **measured,
        )


def has_contract(msg, system):
    return bool(
        (SUBMIT in msg or SUBMIT in system)
        and (
            "three separate tool calls" in msg
            or "MUST be separate tool calls" in system
        )
    )


def policy(rec, history, b, users, events, artifact, name):
    """The online decision sees events since the third user prompt only."""
    turns = [t for t in events if t["j"] > users[2]] if len(users) == 3 else []
    known = artifact is not None
    row = {
        "y": b["passed"],
        "turns": turns,
        "contract": b["contract"],
        "txt": artifact,
        "exit_ok": known,
        "exit": rec["exit_status"],
        "hash_ok": known,
    }
    macro = TerminalMacro(name, delegated=True)
    offered = b["contract"] and any(macro.observe(t) for t in turns)
    if not offered:
        state, keep, lost = "not_armed", len(turns), 0
    elif not known or b["count_mismatch"]:
        state, keep, lost = "unverified", len(turns), b["passed"]
    else:
        state, keep, lost = simulate(row, name)
        assert state != "not_armed"
    suffix = turns[keep:]
    saved = len(suffix)
    amount = sum(price("T", t) for t in suffix)
    assert saved <= b["calls"] and amount <= b["reprice"] + 1e-7
    a = dict(
        acted=int(saved > 0),
        calls=saved,
        lost=lost,
        reprice=amount,
        input=sum(t["i"] for t in suffix),
        cache=sum(t["h"] for t in suffix),
        output=sum(t["o"] for t in suffix),
        cost=sum((history[t["j"]].get("extra") or {}).get("cost") or 0 for t in suffix),
        format_errors=sum(t["format_error"] for t in suffix),
        **{state: 1, "loss_" + state: lost},
    )
    if not suffix:
        return a
    assert all(j < suffix[0]["j"] for j in users)
    assert all(t["j"] > users[2] for t in turns)
    visible = [history[t["j"]] for t in suffix if history[t["j"]].get("usage")]
    spoken = [
        any(
            (part.get("text") or "").strip()
            for output in msg["output"]
            if output["type"] == "message"
            for part in output.get("content", [])
        )
        for msg in visible
    ]
    a["nonempty_messages"] = sum(spoken)
    a["some_text"] = int(any(spoken))
    a["last_text"] = int(bool(spoken and spoken[-1]))
    a["gross_successes"] = b["passed"]
    a["unchanged_passes"] = int(b["passed"] and not lost)
    a["skipped_git_checks"] = int(
        any(
            "git apply --" in t["cmd"] or "git diff --check" in t["cmd"]
            for e in suffix
            for t in e["cmds"]
        )
    )
    if name == "preview":
        output = history[suffix[0]["j"] - 1]
        assert output["type"] == "function_call_output"
        assert output["extra"]["returncode"] == 0
        assert macro.finish(artifact) == SUBMIT
        assert artifact in output["extra"]["raw_output"]
        a["full_raw"] = 1
        a["full_display"] = int(artifact in output["output"])
    return a


def account(n, rec):
    history = json.loads(rec["messages"] or "[]")
    assert rec["reward"] in (None, 0, 1) and bool(rec["resolved"]) == (
        rec["reward"] == 1
    )
    events = list(stream_events(history))
    users = [
        j
        for j, msg in enumerate(history)
        if msg.get("role") == "user"
        and not (msg.get("extra") or {}).get("interrupt_type")
    ]
    assert len(users) <= 3 and (rec["delivered_prompt_order"] or []) == list(
        range(len(users))
    )
    system = next(
        (msg["content"] for msg in history if msg.get("role") == "system"), ""
    )
    contract = len(users) == 3 and has_contract(history[users[2]]["content"], system)
    artifact = identity(rec, history)
    usage_row = {
        k: rec[col] or 0
        for k, col in zip(
            "iho", ["input_tokens", "cached_input_tokens", "output_tokens"]
        )
    }
    present = rec["api_calls"] is not None
    calls = rec["api_calls"] if present else 250
    baseline = price("T", usage_row) if present else 10.0
    if not present:
        assert not events and not rec["resolved"]
    b = dict(
        runs=1,
        calls=calls,
        passed=int(rec["reward"] == 1),
        reprice=baseline,
        input=usage_row["i"],
        cache=usage_row["h"],
        output=usage_row["o"],
        cost=rec["cost_usd"] if rec["cost_usd"] is not None else baseline,
        missing_calls=int(not present),
        missing_verdict=int(rec["reward"] is None),
        missing_cost=int(rec["cost_usd"] is None),
        missing_usage=sum(t["missing_usage"] for t in events),
        failed=int(rec["status"] != "successful"),
        submitted=int(rec["exit_status"] == "Submitted"),
        artifact=int(artifact is not None),
        empty_step=int(artifact == ""),
        contract=int(contract),
        three_turns=int(len(users) == 3),
        third_calls=sum(t["j"] > users[2] for t in events) if len(users) == 3 else 0,
        count_mismatch=int(calls != len(events)),
        price_mismatch=int(
            any(usage_row[key] != sum(t[key] for t in events) for key in usage_row)
        ),
        format_errors=sum(t["format_error"] for t in events),
        **{f"prompts_{len(users)}": 1},
    )
    policies = {
        name: policy(rec, history, b, users, events, artifact, name)
        for name in POLICIES
    }
    return dict(
        n=n,
        model="T",
        run=rec["run"],
        repo=KEY.fullmatch(rec["instance_id"])[1],
        b=b,
        **policies,
    )


def main(root, subset):
    assert subset in ("dev", "held")
    rows = [account(n, r) for n, r in iter_rows(root, subset)]
    result = summarize(rows, intervals=subset == "held", diagnostics=subset == "held")
    result["draws"] = REPS if subset == "held" else 0
    result["seed"] = SEED
    result["partition"] = subset
    return rounded(result)


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]), sys.argv[2]), indent=2, sort_keys=True))
