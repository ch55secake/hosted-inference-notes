"""Check task references, configured models and grades against a second public projection."""

import argparse
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal
from http.client import IncompleteRead
from pathlib import Path

from acquire import collect_metadata, detail_record, paths
from sources import (
    HERE,
    MODELS,
    ReadOnly,
    check,
    encoded,
    lines,
    log,
    public_rows,
    utc,
    write_once,
)


def verify_projection(data, row, details):
    check(detail_record(data, row) == details, "changed public detail")
    conf = data["config"]
    revision = conf["task"]["ref"]
    check(re.fullmatch(r"sha256:[0-9a-f]{64}", revision), "task revision format")
    verifier = conf["verifier"]
    agent = conf["agent"]
    requested = agent["model_name"]
    check(
        requested == row["model_provider"] + "/" + row["model_name"], "request differs"
    )
    allowed = ("disable", "max_timeout_sec", "override_timeout_sec", "version")
    vals = {k: verifier[k] for k in allowed if k in verifier}
    check(
        all(v is None or isinstance(v, (bool, int, float)) for v in vals.values()),
        "verifier value",
    )
    return {
        "id": row["id"],
        "task_ref": revision,
        "request_model": requested,
        "verifier_config": vals,
        "verifier_other_fields": len(verifier) - len(vals),
        "has_task_version": "version" in conf["task"],
        "has_verifier_version": "version" in verifier
        or "version" in (data.get("verifier") or {}),
        "has_trial_version": any("version" in k for k in data),
    }


def audit_detail(client, row):
    detail, _ = paths(client.root, row)
    target = client.root / "audit" / row["split"] / row["model_name"] / detail.name
    if target.is_file():
        previous = json.loads(target.read_bytes())
        check(previous["id"] == row["id"], "cached audit")
        return previous
    data = json.loads(client.detail(row["id"]))
    checks = detail_record(data, row)
    write_once(detail, lines([checks]))
    record = verify_projection(data, row, json.loads(detail.read_bytes()))
    write_once(target, lines([record]))
    return record


def audit_metadata(root):
    summary = {}
    annotations = {}
    for model, (filename, _, job, *unused) in MODELS.items():
        records = json.loads(
            (root / "jobs" / (job + ".json")).read_bytes(), parse_float=Decimal
        )["items"]
        metrics = json.loads((root / filename).read_bytes(), parse_float=Decimal)[
            "metrics"
        ]
        prices = [x["cost_usd"] for x in records if x["cost_usd"] is not None]
        sums = {
            k: sum(x[k] for x in records if x[k] is not None)
            for k in ("input_tokens", "cache_tokens", "output_tokens", "reward")
        }
        for r in records:
            metrics_reward = r["evals"]["reward"]["metrics"]
            check(
                len(metrics_reward) == 1 and metrics_reward[0].get("reward") in (0, 1),
                "eval structure",
            )
            annotations[r["id"]] = metrics_reward[0]["reward"]
        summary[model] = {
            "trials_equal": len(records) == metrics["n_trials"],
            "successes_equal": sums["reward"] == metrics["successes"],
            "cached_tokens_equal": sums["cache_tokens"]
            == metrics["cached_input_tokens"],
            "job_input_equals_submission_uncached_input": sums["input_tokens"]
            == metrics["uncached_input_tokens"],
            "completion_tokens_equal": sums["output_tokens"]
            == metrics["output_tokens"],
            "job_input_plus_output_equals_submission_total": sums["input_tokens"]
            + sums["output_tokens"]
            == metrics["total_tokens"],
            "job_rewards_differ_from_job_evals": sum(
                r["reward"] != annotations[r["id"]] for r in records
            ),
            "job_null_price_count": len(records) - len(prices),
            "job_nonmissing_price_sum_usd": str(sum(prices)),
            "submission_total_usd": str(metrics["total_cost_usd"]),
            "price_equal_rounded_cent": round(sum(prices), 2)
            == metrics["total_cost_usd"],
        }
    return summary, annotations


def audit_each(client, selected, workers):
    results = {}
    errors = Counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(audit_detail, client, row): row for row in selected}
        for future in as_completed(pending):
            row = pending[future]
            try:
                record = future.result()
            except (
                KeyError,
                TypeError,
                ValueError,
                OSError,
                IncompleteRead,
                RuntimeError,
            ) as exc:
                record = {"id": row["id"], "error": type(exc).__name__}
                errors[type(exc).__name__] += 1
                if type(exc) is ValueError and str(exc) in (
                    "verifier value",
                    "task revision format",
                    "request differs",
                    "changed public detail",
                    "existing artifact differs",
                ):
                    record["reason"] = str(exc)
            log(client.root / "audit-log.jsonl", {"time": utc(), **record})
            results[row["id"]] = record
            if len(results) % 100 == 0 or len(results) == len(selected):
                print(
                    len(results),
                    "/",
                    len(selected),
                    "audit errors",
                    dict(errors),
                    flush=True,
                )
    return [results[row["id"]] for row in selected]


def reconcile(root, split, selected, annotations, audited):
    output = []
    for row, record in zip(selected, audited, strict=True):
        check(record["id"] == row["id"], "order")
        detail, _ = paths(root, row)
        item = (
            json.loads(detail.read_bytes())
            if detail.exists()
            else {
                "id": row["id"],
                "agent_execution_us": None,
                "grade": None,
                "grade_equal": None,
                "missing_detail": True,
            }
        )
        evaluation = annotations[row["id"]]
        item.update(
            {
                "job_eval_reward": evaluation,
                "job_eval_equal": evaluation == row["reward"],
            }
        )
        item.update(
            {
                "audit_" + k if k in ("error", "reason") else k: v
                for k, v in record.items()
            }
        )
        output.append(item)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    rows, submissions = public_rows(args.raw)
    collect_metadata(rows, submissions)
    summary, annotations = audit_metadata(args.raw)
    write_once(args.raw / "job-comparison.json", (encoded(summary) + "\n").encode())
    client = None if args.offline else ReadOnly(args.raw).anonymous()
    for split in ("dev", "test"):
        if args.split not in ("all", split):
            continue
        selected = [x for x in rows if x["split"] == split]
        target = args.raw / (split + "-audit.jsonl")
        if client:
            records = audit_each(client, selected, args.workers)
            target.write_bytes(lines(records))
        else:
            records = list(map(json.loads, target.read_bytes().splitlines()))
        output = reconcile(args.raw, split, selected, annotations, records)
        path = split + "-details.jsonl"
        (args.raw / path).write_bytes(lines(output))
        if (HERE / path).exists():
            check(
                (HERE / path).read_bytes() == lines(output), "published detail differs"
            )
        print(
            split,
            "detail rows",
            len(output),
            "reward differences",
            Counter(x["grade_equal"] for x in output),
        )


if __name__ == "__main__":
    main()
