# /// script
# requires-python = ">=3.11"
# dependencies = ["pyarrow==22.0.0"]
# ///
"""Post-freeze audit of what the two policies would omit on Terra.

Count output-item types and inspect tool-result coverage. Nothing from the
archive is executed. This script emits counts and no conversation text.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq

from corroborate import digest
from fetch import valid
from guard import SUBMIT


def examine(base):
    rows = {}
    with (base / "held-scores.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["model"] != "T" or row["n"] == 378:
                continue
            rows[row["run"], row["n"]] = row
    assert len(rows) == 1677
    out = defaultdict(Counter)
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
                row = rows.pop((run, n))
                msgs = json.loads(rec["messages"])
                mask = [
                    (
                        bool(v.get("usage")),
                        bool((v.get("extra") or {}).get("interrupt_type")),
                    )
                    for v in msgs
                ]
                assert all(not (a and b) for a, b in mask)
                events = [i for i, pair in enumerate(mask) if any(pair)]
                users = [
                    i
                    for i, v in enumerate(msgs)
                    if v.get("role") == "user" and not mask[i][1]
                ]
                assert len(users) == 1 and users[0] < events[0]
                assert len(events) == rec["api_calls"] == row["b"]["calls"]
                assert int(rec["reward"] == 1) == row["b"]["passed"]
                instruction = msgs[users[0]]["content"]
                out["all"]["attempts"] += 1
                out["all"]["three_steps"] += all(
                    phrase in instruction
                    for phrase in (
                        "three separate tool calls",
                        "intended source changes",
                        SUBMIT,
                    )
                )
                out["all"]["nonempty"] += bool(rec["submission"])
                for name in ("preview", "preflight", "on_error", "inspected"):
                    calls = row[name]["calls"]
                    if calls == 0:
                        continue
                    start = events[-calls]
                    suffix = [msgs[i] for i in events[-calls:]]
                    totals = out[name]
                    totals["attempts"] += 1
                    totals["calls"] += calls
                    totals["ordinary_users_after"] += sum(i >= start for i in users)
                    # Responses lacking tool invocations are represented by
                    # an error message. Any model prose is unavailable.
                    totals["missing_responses"] += sum(
                        not bool(v.get("usage")) for v in suffix
                    )
                    output = [
                        [x for x in v.get("output", []) if x["type"] == "message"]
                        for v in suffix
                    ]
                    totals["has_message"] += any(bool(v) for v in output)
                    totals["calls_with_message"] += sum(bool(v) for v in output)
                    totals["last_has_message"] += bool(output[-1])
                    totals["last_has_nonempty_text"] += any(
                        (z.get("text") or "").strip()
                        for v in output[-1]
                        for z in v.get("content", [])
                    )
                    totals["logged_text_chars"] += sum(
                        len(z.get("text") or "")
                        for records in output
                        for v in records
                        for z in v.get("content", [])
                    )
                    if name == "preflight":
                        # The primary broad scan counts even --stat. Separate
                        # commands naming a check from those naming only --stat.
                        intervening = suffix[:-1]
                        calls = [
                            json.loads(item["arguments"])["command"]
                            for v in intervening
                            for item in v.get("output", [])
                            if item.get("type") == "function_call"
                        ]
                        flags = (
                            "git diff --check",
                            "git apply --check",
                            "git apply --reverse --check",
                        )
                        check = any(f in cmd for f in flags for cmd in calls)
                        stat = any("git apply --stat" in cmd for cmd in calls)
                        scanned = any(
                            "git apply --" in cmd or "git diff --check" in cmd
                            for cmd in calls
                        )
                        assert scanned == bool(row[name]["checks"])
                        assert scanned == (check or stat)
                        totals["git_check"] += check
                        totals["git_stat"] += stat
                        totals["git_stat_only"] += stat and not check
                    if name in ("preview", "inspected"):
                        tool = msgs[start - 1]
                        assert tool["type"] == "function_call_output"
                        totals["patch_in_ordinary_output"] += (
                            rec["submission"] in tool["output"]
                        )
                        totals["patch_in_raw_output"] += (
                            rec["submission"] in tool["extra"]["raw_output"]
                        )
    assert len(rows) == 0
    return out


if __name__ == "__main__":
    print(json.dumps(examine(Path(sys.argv[1])), sort_keys=True, indent=2))
