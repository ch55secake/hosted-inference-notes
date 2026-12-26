"""Record the original public acquisition windows, checksums and failed attempts.

The snapshot documents download history. Times and raw HTTP body digests are
descriptive, while replay checks all projected data and every ATIF byte.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from sources import (
    COMMIT,
    MODELS,
    RETRY_DELAYS,
    SDK_COMMIT,
    check,
    digest,
    encoded,
    write_once,
)


def source_snapshot(root):
    events = list(map(json.loads, (root / "requests.jsonl").read_bytes().splitlines()))
    pilot = root / "sample-requests.jsonl"
    if pilot.exists():
        for tid, status, time, length, sha in map(
            json.loads, pilot.read_bytes().splitlines()
        ):
            events.append(
                {
                    "tag": "atif/" + tid,
                    "time": time,
                    "status": status,
                    "attempt": 1,
                    "bytes": length,
                    "sha256": sha,
                }
            )
    summary = {}
    for model, (filename, expected, job, *unused) in MODELS.items():
        submission = (root / filename).read_bytes()
        check(digest(submission) == expected, "bad submission")
        bulk = (root / "jobs" / (job + ".json")).read_bytes()
        selected = json.loads(bulk)["items"]
        summary[model] = {
            "file_date": filename[:10],
            "display_date": json.loads(submission)["metadata"]["date"],
            "job_first_start_utc": min(row["started_at"] for row in selected),
            "job_last_end_utc": max(row["finished_at"] for row in selected),
            "hub_bulk_sha256": digest(bulk),
            "hub_bulk_bytes": len(bulk),
        }
    rows = [
        json.loads(b)
        for split in ("dev", "test")
        if (root / (split + "-sessions.jsonl")).exists()
        for b in (root / (split + "-sessions.jsonl")).read_bytes().splitlines()
    ]
    pinned = {x["id"]: x for x in rows}
    retrieved = set()
    for event in events:
        if event["tag"].startswith("atif/") and event["status"] == 200:
            tid = event["tag"].split("/")[1]
            target = pinned[tid]
            check(
                event["bytes"] == target["bytes"]
                and event["sha256"] == target["sha256"],
                "log digest mismatch",
            )
            retrieved.add(tid)
    check(len(pinned) == len(rows) and len(rows) > 0, "metadata count")
    tags = sorted({event["tag"].split("/")[0] for event in events})
    attempts = {}
    for tag in tags:
        found = [r for r in events if r["tag"].startswith(tag + "/") or r["tag"] == tag]
        attempts[tag] = {
            "requests": len(found),
            "status_counts": dict(Counter(str(x["status"]) for x in found)),
            "distinct_objects": len({x["tag"] for x in found}),
            "first_request_utc": min(x["time"] for x in found),
            "last_request_utc": max(x["time"] for x in found),
            "automatic_retries": sum(x["attempt"] > 1 for x in found),
        }
    return {
        "github_commit": COMMIT,
        "sdk_reference": SDK_COMMIT,
        "jobs": summary,
        "client_retry_delays_seconds": list(RETRY_DELAYS),
        "http": attempts,
        "failures": [
            {k: x[k] for k in ("tag", "attempt", "status", "time")}
            for x in events
            if x["status"] != 200
        ],
        "atif": {
            "planned": len(rows),
            "verified": len(retrieved),
            "missing_ids": sorted(set(pinned) - retrieved),
            "bytes": sum(pinned[t]["bytes"] for t in retrieved),
            "unique_digest_count": len({pinned[t]["sha256"] for t in retrieved}),
            "unique_session_count": len(
                {
                    pinned[t]["session_sha256"]
                    for t in retrieved
                    if pinned[t]["session_sha256"]
                }
            ),
            "schemas": dict(Counter(pinned[t]["schema"] for t in retrieved)),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    record = source_snapshot(args.raw)
    target = (encoded(record) + "\n").encode()
    write_once(args.raw / ("acquisition-" + digest(target)[:12] + ".json"), target)
    print(record["atif"])


if __name__ == "__main__":
    main()
