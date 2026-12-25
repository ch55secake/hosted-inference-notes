# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Read the public Handoff Debt release. Write only counts, timings and labels."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

import duckdb

REV = "79244eedc9d58349da0fcf1a2e05916e0ac5af00"
URL = "https://huggingface.co/datasets/kc-academy/handoff-debt/"
DIGEST = "915a6825fa4b535bc21d7068eb301aa9da242a7d540332cf3d688e58035963ff"


def retrieve(root):
    manifest = urllib.request.urlopen(URL + f"raw/{REV}/checksums.jsonl", timeout=60).read()
    assert sha256(manifest).hexdigest() == DIGEST

    def fetch(record):
        name = record["file"]
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and sha256(path.read_bytes()).hexdigest() == record["sha256"]:
            return path
        for attempt in range(5):
            try:
                url = URL + f"resolve/{REV}/{name}"
                with urllib.request.urlopen(url, timeout=90) as response:
                    data = response.read()
                if sha256(data).hexdigest() != record["sha256"]:
                    raise ValueError(f"checksum mismatch: {name}")
                path.write_bytes(data)
                return path
            except (urllib.error.URLError, TimeoutError, ValueError):
                if attempt == 4:
                    raise
                time.sleep(2 ** attempt)

    records = [json.loads(line) for line in manifest.splitlines()]
    files = [r for r in records if r["file"].startswith(
        ("data/checkpoints/", "data/runs/", "data/events/", "data/handoffs/"))]
    assert len(files) == 338
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(fetch, files))


def records(db, root, name, columns):
    table = str(root / "data" / name / "*.parquet")
    rows = db.execute(f"select {columns} from read_parquet(?)", [table])
    keys = [column[0] for column in rows.description]
    return [dict(zip(keys, row)) for row in rows.fetchall()]


def collect(root):
    db = duckdb.connect(config={"threads": 3})
    ck = records(db, root, "checkpoints",
                 "initial_run_id, checkpoint_id, checkpoint_kind, step, validation_passed")
    runs = records(db, root, "runs", """
        run_id, instance_id, initial_run_id, checkpoint_id, predecessor, successor,
        attempt, handoff_view, validation_passed, agent_seconds, validation_seconds,
        agent_events, prompt_tokens, completion_tokens, has_run_error,
        (summary_json->>'official_resolved')::boolean as official,
        (summary_json->>'final_diff_matches_checkpoint')::boolean as unchanged,
        json_extract(timings_json, '$.phases.lifecycle_checkpoint_validation.per_checkpoint') as audited
    """)
    assert (len(ck), len(runs)) == (510, 6665)
    wanted = {r["run_id"] for r in runs if r["attempt"] == "initial"}
    lookup = defaultdict(dict)
    for c in ck:
        lookup[c["initial_run_id"]][c["checkpoint_id"]] = c
    # The only things retained about the two prompts are equality and whether
    # the longer history is the shorter one with extra events appended.
    prompts = db.execute("""
        select run_id, rendered_prompt from read_parquet(?)
        where handoff_view in ('raw_trace','repo_only')
    """, [str(root / "data/handoffs/*.parquet")]).fetchall()
    text = dict(prompts)
    versions = defaultdict(dict)
    for r in runs:
        if r["attempt"] == "r01" and r["run_id"] in text:
            point = lookup[r["initial_run_id"]][r["checkpoint_id"]]["checkpoint_kind"]
            versions[r["initial_run_id"], r["successor"], r["handoff_view"]][point] = text[r["run_id"]]
    matched = 0
    for (_, _, view), histories in versions.items():
        if "post_first_validation_result" not in histories:
            continue
        before = histories["first_meaningful_modification"]
        after = histories["post_first_validation_result"]
        if view == "repo_only":
            assert before == after
        else:
            end = "=== PREVIOUS AGENT RAW TRACE ENDS ==="
            assert end in before and end in after
            assert after.startswith(before.split(end)[0]) and after.split(end)[-1] == before.split(end)[-1]
            assert len(after) > len(before)
        matched += 1
    assert matched == 2 * 205 * 3
    # Store only usage metadata, plus a short-lived map from responses to
    # lifecycle event numbers for locating the cuts in the predecessor.
    marks = defaultdict(list)
    states = {}
    usage = {}
    for file in sorted((root / "data" / "events").glob("*.parquet")):
        rows = db.execute("""
            select run_id, step, event_type,
                   event_json->>'$.raw.timestamp',
                   event_json->>'$.raw.llm_response_id',
                   event_json->'$.raw.value.stats.usage_to_metrics',
                   event_json->>'$.raw.observation.exit_code',
                   event_json->>'$.git.head', event_json->>'$.git.diff',
                   event_json->>'$.git.status_short', event_json->>'$.raw.tool_name'
            from read_parquet(?)
            where source_json_valid and
                (ends_with(run_id, '/initial') or
                 (event_type='ConversationStateUpdateEvent' and contains(event_json,'prompt_tokens')))
            order by run_id, step
        """, [str(file)]).fetchall()
        for run, step, kind, stamp, response, payload, status, head, diff, short, tool in rows:
            if run in wanted:
                marks[run].append((step, stamp, kind, response))
                if any(step == c["step"] for c in lookup[run].values()):
                    states[run, step] = ((head, diff, short), status, tool)
            if payload:
                values = json.loads(payload)
                if "default" not in values:
                    continue
                turns = {k: [(v["response_id"], v["prompt_tokens"], v["completion_tokens"])
                             for v in entry["token_usages"]] for k, entry in values.items()}
                if run not in usage or step > usage[run][0]:
                    usage[run] = (step, turns)
    out = []
    mismatches = []
    for r in runs:
        name = r.pop("run_id")
        audit = json.loads(r.pop("audited") or "[]")
        arm = r.pop("handoff_view")
        r["view"] = arm
        r.pop("initial_run_id")
        track = usage.get(name, (None, {}))[1]
        assert not (set(track) - {"default", "condenser"})
        calls = track.get("default", [])
        folds = track.get("condenser", [])
        if r["prompt_tokens"] is not None:
            actual = tuple(sum(z[i] for z in calls) for i in (1, 2))
            if actual != (r["prompt_tokens"], r["completion_tokens"]):
                mismatches.append((r["attempt"], bool(calls), actual, r["prompt_tokens"], r["completion_tokens"]))
        r["calls"] = [z[1:] for z in calls]
        r["folds"] = [z[1:] for z in folds]
        if name in wanted:
            recorded = sorted(marks[name])
            assert len(recorded) == len(set(m[0] for m in recorded))
            index = {ref: n for n, (ref, _, _) in enumerate(calls)}
            subs = {ref: n for n, (ref, _, _) in enumerate(folds)}
            start = datetime.fromisoformat(recorded[0][1])
            r["cuts"] = {}
            first = min((c["step"] for c in lookup[name].values()), default=None)
            for key, c in lookup[name].items():
                early = [m for m in recorded if m[0] <= c["step"]]
                assert early[-1][0] == c["step"]
                at = max((index[m[3]] for m in early if m[3] in index), default=-1) + 1
                nfolds = max((subs[m[3]] for m in early if m[3] in subs), default=-1) + 1
                future = min((index[m[3]] for m in recorded[len(early):] if m[3] in index), default=len(calls))
                dt = (datetime.fromisoformat(early[-1][1]) - start).total_seconds()
                state, status, tool = states[name, c["step"]]
                assert at == future and at > 0 and 0 <= dt <= r["agent_seconds"]
                if c["checkpoint_kind"] == "post_first_validation_result":
                    assert tool == "terminal" and status is not None
                r["cuts"][key] = dict(kind=c["checkpoint_kind"], step=c["step"],
                                      passed=c["validation_passed"], at=at, next=future,
                                      folds=nfolds, seconds=round(dt, 3), event=early[-1][2],
                                      equal_git=state == states[name, first][0], exit=status)
                check = [x for x in audit if x["checkpoint_id"] == key]
                assert len(check) == 1 and check[0]["passed"] == c["validation_passed"]
        out.append(r)
    print(f"{len(out)} runs, {len(usage)} event ledgers, {len(mismatches)} count differences", mismatches[:6])
    assert len({r["instance_id"] for r in out}) == 75
    (root / "usage.json").write_text(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    if "--cached" not in sys.argv:
        retrieve(root)
    if "--download-only" not in sys.argv:
        collect(root)
