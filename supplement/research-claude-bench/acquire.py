"""Passively acquire public ATIF objects for a fixed, grade-independent task list."""

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from http.client import IncompleteRead
from pathlib import Path

from sources import (
    HERE,
    MODELS,
    ReadOnly,
    check,
    digest,
    encoded,
    lines,
    log,
    public_rows,
    utc,
    write_once,
)


def duration(start, finish):
    if start is None or finish is None:
        return None
    first, last = (datetime.fromisoformat(t) for t in (start, finish))
    delta = last - first
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def detail_record(data, row):
    """Verify the public detail and project out users, configuration and task content."""
    for key in ("id", "job_id", "task_name"):
        check(data[key] == row[key], "detail_" + key)
    check(data["job_visibility"] == "public", "not_public")
    info = data.get("agent_info") or {}
    model = info.get("model_info") or {}
    check(
        info["name"] == row["agent_name"] and info["version"] == row["agent_version"],
        "detail_agent",
    )
    check(
        model.get("name") == row["model_name"]
        and model.get("provider") == row["model_provider"],
        "detail_model",
    )
    expected = f"trials/{row['id']}/trajectory.json"
    path = data.get("trajectory_path")
    check(path is None or path == expected, "unexpected_artifact")
    grade = ((data.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    check(grade is None or grade in (0, 1), "unexpected_grade_type")
    item = {
        "id": row["id"],
        "has_trajectory": path is not None,
        "grade": grade,
        "grade_equal": None if grade is None else grade == row["reward"],
        "timestamps_equal": row["started_at"] == data["started_at"]
        and row["finished_at"] == data["finished_at"],
    }
    for key in ("environment_setup", "agent_setup", "agent_execution", "verifier"):
        phase = data.get(key) or {}
        start = phase.get("started_at")
        finish = phase.get("finished_at")
        item[key + "_start"] = start
        item[key + "_end"] = finish
        item[key + "_us"] = duration(start, finish)
    item["trial_us"] = duration(row["started_at"], row["finished_at"])
    return item


def envelope(raw, row):
    """Structural eligibility. Never read tool arguments, messages, observations or outputs."""
    obj = json.loads(raw)
    agent = obj["agent"]
    steps = obj["steps"]
    check(isinstance(steps, list) and isinstance(agent, dict), "invalid_ATIF_shape")
    names = {step.get("model_name") for step in steps if step.get("model_name")}
    main = row["model_name"]
    allowed = {main, row["model_provider"] + "/" + main}
    return {
        "id": row["id"],
        "sha256": digest(raw),
        "bytes": len(raw),
        "schema": obj.get("schema_version"),
        "agent_equal": agent.get("name") == row["agent_name"]
        and agent.get("version") == row["agent_version"],
        "model_equal": agent.get("model_name") in allowed,
        "model_count": len(names),
        "step_models_equal": bool(names) and names <= allowed,
        "model_named_steps": sum(bool(x.get("model_name")) for x in steps),
        "steps": len(steps),
        "tool_calls": sum(len(s.get("tool_calls") or []) for s in steps),
    }


def paths(root, row):
    split = row["split"]
    model = row["model_name"]
    name = row["id"] + ".json"
    return root / "details" / split / model / name, root / "atif" / split / model / name


def released(split, suffix):
    path = HERE / (split + "-" + suffix + ".jsonl")
    items = list(map(json.loads, path.read_bytes().splitlines()))
    pins = {item["id"]: item for item in items}
    check(len(pins) == len(items), "duplicate release UUID")
    return pins


def pin_entry(item, session):
    check(item["id"] == session["id"], "wrong entry")
    if "error" not in item:
        check(
            session.get("sha256") == item["sha256"]
            and session.get("bytes") == item["bytes"],
            "unrecognized trajectory",
        )


def acquire(client, row, session, expected_detail):
    detail, artifact = paths(client.root, row)
    if detail.exists():
        checks = json.loads(detail.read_bytes())
        check(checks["id"] == row["id"], "cached_detail")
    else:
        checked = json.loads(client.detail(row["id"]))
        checks = detail_record(checked, row)
    check(
        all(expected_detail[k] == v for k, v in checks.items()), "detail fields differ"
    )
    write_once(detail, (encoded(checks) + "\n").encode())
    if not checks["has_trajectory"]:
        return {"id": row["id"], "error": "no_trajectory"}
    if artifact.exists():
        raw = artifact.read_bytes()
    else:
        raw = client.trajectory(row["id"])
    info = envelope(raw, row)
    pin_entry(info, session)
    if not artifact.exists():
        write_once(artifact, raw)
    return info


def collect(client, rows, workers):
    results = {}
    errors = Counter()
    split = rows[0]["split"]
    sessions = released(split, "sessions")
    details = released(split, "details")
    check(
        set(sessions) == set(details) == {row["id"] for row in rows},
        "ledger IDs differ",
    )
    with ThreadPoolExecutor(max_workers=workers) as pool:
        submitted = {
            pool.submit(
                acquire, client, row, sessions[row["id"]], details[row["id"]]
            ): row
            for row in rows
        }
        for future in as_completed(submitted):
            row = submitted[future]
            tid = row["id"]
            try:
                result = future.result()
            except (
                KeyError,
                TypeError,
                ValueError,
                OSError,
                IncompleteRead,
                RuntimeError,
            ) as exc:
                result = {"id": tid, "error": type(exc).__name__}
                if type(exc) is ValueError and len(str(exc)) < 60:
                    result["message"] = str(exc)
            results[tid] = result
            if "error" in result:
                errors[result["error"]] += 1
            log(
                client.root / "progress.jsonl",
                {"time": utc(), "split": row["split"], **result},
            )
            if len(results) % 20 == 0 or len(results) == len(rows):
                print(
                    row["split"],
                    len(results),
                    "/",
                    len(rows),
                    "errors",
                    dict(errors),
                    flush=True,
                )
    return [results[row["id"]] for row in rows]


def collect_metadata(rows, submissions):
    check(
        json.loads((HERE / "submissions.json").read_bytes()) == submissions,
        "repository pin",
    )
    for split in ("dev", "test"):
        selected = [row for row in rows if row["split"] == split]
        check(
            lines(selected) == (HERE / (split + ".jsonl")).read_bytes(),
            "metadata projection differs",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument(
        "--split", choices=["dev", "test", "all", "metadata"], default="dev"
    )
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    args = parser.parse_args()
    client = ReadOnly(args.raw).anonymous()
    rows, submissions = public_rows(args.raw, client)
    collect_metadata(rows, submissions)
    if args.split == "metadata":
        return
    for split in ("dev", "test"):
        if args.split not in (split, "all"):
            continue
        splitrows = [row for row in rows if row["split"] == split]
        splitrows.sort(key=lambda r: r["trial_rank"])
        records = collect(client, splitrows, args.workers)
        result = {x["id"]: x for x in records}
        ordered = [result[x["id"]] for x in rows if x["split"] == split]
        (args.raw / (split + "-inventory.jsonl")).write_bytes(lines(ordered))
        for model in MODELS:
            ss = [result[x["id"]] for x in splitrows if x["model_name"] == model]
            print(
                split,
                model,
                "retrieved",
                sum("error" not in x for x in ss),
                "/",
                len(ss),
                flush=True,
            )
        check(
            not any("error" in item for item in ordered),
            "one or more acquisitions failed; see progress.jsonl",
        )


if __name__ == "__main__":
    main()
