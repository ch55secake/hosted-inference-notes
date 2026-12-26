# /// script
# requires-python = ">=3.11"
# dependencies = ["pyarrow==22.0.0"]
# ///
"""Passively normalize the public SWE-TaskFlow single-prompt release.

Keep all original text, IDs and response metadata in the supplied data directory.
No generated program, shell action or test is executed.
"""

import json
import re
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pyarrow.parquet as pq

from fetch import MANIFEST, valid
from guard import SUBMIT

MODEL = {"terra": "T", "luna": "L", "mini": "M", "gemini_3_7_flash": "G"}
FIELDS = [
    "condition",
    "model",
    "run",
    "instance_id",
    "task_record_sha256",
    "status",
    "reward",
    "resolved",
    "cost_usd",
    "cost_source",
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "api_calls",
    "exit_status",
    "submission",
    "messages",
]
KEY = re.compile(r"^instance_(.*)-([a-f0-9]{40})(?:-v(?:[a-f0-9]{40}|nan))?$")


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def usage(data):
    return {
        "i": data["input_tokens"],
        "h": (data.get("input_tokens_details") or {}).get("cached_tokens") or 0,
        "o": data["output_tokens"],
    }


def extract(row, rank):
    key = row["instance_id"]
    model = MODEL[row["model"]]
    assert row["condition"] == "single_prompt"
    assert row["reward"] in (0, 1, None)
    assert (row["reward"] == 1) == bool(row["resolved"])
    text = row["submission"]
    messages = json.loads(row["messages"] or "[]")
    turns = []
    tools = {}
    errors = {}
    interrupts = {}
    no_tools = set()
    exit_ok = False
    tasks = []
    submission_digest = None
    system = ""
    for j, msg in enumerate(messages):
        extra = msg.get("extra") or {}
        if msg.get("role") == "system":
            system = msg["content"]
        elif msg.get("role") == "user":
            if extra.get("interrupt_type"):
                interrupts[j] = extra["interrupt_type"]
                if "No tool calls found in the response" in str(msg.get("content")):
                    no_tools.add(j)
            elif isinstance(msg.get("content"), str):
                tasks.append(msg["content"])
        elif msg.get("role") == "exit":
            exit_ok = msg.get("content") == text and extra.get("submission") == text
            for item in extra.get("prompt_records") or []:
                submission_digest = item.get("submitted_patch_sha256")
                for entry in (item.get("issue_phase") or {}).get("usage_records") or []:
                    assert entry["message_index"] not in errors
                    errors[entry["message_index"]] = entry["usage"]
        elif msg.get("type") == "function_call_output":
            act = tools.get(msg["call_id"])
            if act is not None:
                act["rc"] = extra.get("returncode")
                if "patch.txt" in act["cmd"]:
                    raw = extra.get("raw_output")
                    if isinstance(raw, str) and len(raw) <= 2**21:
                        act["raw"] = raw
        elif msg.get("usage") is not None:
            calls = []
            for item in msg.get("output") or []:
                if item.get("type") != "function_call":
                    continue
                try:
                    cmd = json.loads(item["arguments"]).get("command")
                except (ValueError, AttributeError, KeyError, TypeError):
                    cmd = None
                if item.get("name") != "bash" or not isinstance(cmd, str):
                    cmd = ""
                act = {"cmd": cmd}
                calls.append(act)
                tools[item["call_id"]] = act
            turns.append(
                dict(j=j, **usage(msg["usage"]), c=extra.get("cost"), cmds=calls)
            )
    for j, kind in interrupts.items():
        u = errors.get(j)
        recorded = usage(u) if u is not None else {"i": 0, "h": 0, "o": 0}
        turns.append(
            dict(
                j=j,
                **recorded,
                c=None,
                cmds=[],
                missing_usage=u is None,
                format_error=kind == "FormatError" and j in no_tools,
            )
        )
    assert not (errors.keys() - interrupts.keys())
    turns.sort(key=lambda t: t["j"])
    # Include hidden formatting failures and compare both ledgers. Discrepancies
    # in successful rows are never silently removed from the denominator.
    all_used = [sum(t[k] for t in turns) for k in "iho"]
    reported = [
        row[f] for f in ["input_tokens", "cached_input_tokens", "output_tokens"]
    ]
    complete = all_used == reported and len(turns) == row["api_calls"]
    visible_cost = sum(t["c"] or 0 for t in turns)
    control = SUBMIT in system or (tasks and SUBMIT in tasks[0])
    contract = (
        bool(control)
        and bool(tasks)
        and (
            "three separate tool calls" in tasks[0]
            or "MUST be separate tool calls" in system
        )
    )
    if submission_digest is not None and text is not None:
        hash_ok = digest(text) == submission_digest
    else:
        hash_ok = None
    return {
        "n": rank,
        "repo": KEY.fullmatch(key)[1],
        "m": model,
        "r": row["run"],
        "c": row["cost_usd"],
        "cost_type": row["cost_source"],
        "visible_cost": visible_cost,
        "i": reported[0],
        "h": reported[1],
        "o": reported[2],
        "k": row["api_calls"],
        "status": row["status"],
        "exit": row["exit_status"],
        "y": int(row["reward"] == 1),
        "missing_reward": row["reward"] is None,
        "txt": text,
        "turns": turns,
        "complete": complete,
        "contract": contract,
        "hash_ok": hash_ok,
        "exit_ok": exit_ok,
        "errors": len(errors),
        "interrupts": Counter(interrupts.values()),
    }


def iter_archive(base, subset):
    paths = [
        base / name
        for name in sorted(MANIFEST, key=lambda x: (x.startswith("gemini"), x))
    ]
    assert len(paths) == 12 and all(valid(path) for path in paths)
    first = pq.read_table(
        paths[0], columns=["instance_id", "task_record_sha256"]
    ).to_pylist()
    ids = {r["instance_id"]: r["task_record_sha256"] for r in first}
    assert len(ids) == 700 == len({KEY.fullmatch(key)[2] for key in ids})
    ranks = {
        k: i + 1
        for i, k in enumerate(sorted(ids, key=lambda k: digest("rescue-v1/" + k)))
    }
    for path in paths:
        print("extracting", path.name, file=sys.stderr)
        file = pq.ParquetFile(path)
        n = 0
        for batch in file.iter_batches(batch_size=2, columns=FIELDS, use_threads=False):
            for j, uid in enumerate(batch.column("instance_id")):
                key = uid.as_py()
                if (ranks[key] <= 140) != (subset == "dev"):
                    continue
                row = {name: batch.column(name)[j].as_py() for name in FIELDS}
                assert row["task_record_sha256"] == ids[key]
                yield extract(row, ranks[key])
                n += 1
        assert n == (140 if subset == "dev" else 560)


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    subset = sys.argv[2]
    if subset not in ("dev", "held"):
        raise SystemExit("specify dev or held")
    seen = set()
    with (directory / f"{subset}-trace.jsonl").open("w") as stream:
        for row in iter_archive(directory, subset):
            index = (row["n"], row["m"], row["r"])
            assert index not in seen
            seen.add(index)
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
