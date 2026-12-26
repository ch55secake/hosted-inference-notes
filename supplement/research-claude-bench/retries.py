"""Compare the published UUIDs against every public attempt in the three jobs.

Only retry structure is retained for prior attempts. No trajectory, result,
reward, tokens, or price from a nonselected attempt enters these ledgers.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from sources import (
    HERE,
    MODELS,
    PUBLIC,
    ReadOnly,
    check,
    digest,
    encoded,
    labels,
    write_once,
)


def summarize(primary, all_rows, model):
    job = MODELS[model][2]
    groups = defaultdict(list)
    for row in all_rows:
        check(
            row["job_id"] == job and row["model_name"] == model,
            "retry model or job differs",
        )
        groups[row["name"]].append(row)
    check(
        set(groups) == {x["name"] for x in primary} and len(groups) == len(primary),
        "retry groups",
    )
    check(len({x["id"] for x in all_rows}) == len(all_rows), "duplicate trial")
    fixed = labels()
    stats = {key: Counter() for key in ("dev", "test", "all")}
    for selected in primary:
        rows = groups[selected["name"]]
        ordered = sorted(rows, key=lambda x: x["attempt"])
        check(ordered[0]["id"] == selected["id"], "selected ID is not attempt 1")
        check(
            [r["attempt"] for r in ordered] == list(range(1, len(rows) + 1)),
            "attempt order",
        )
        check(
            len(rows) == selected["n_attempts"] == selected["retry_count"] + 1,
            "retry count",
        )
        check(
            all(r["task_name"] == selected["task_name"] for r in rows),
            "task disagreement",
        )
        check(
            selected["retry_index"] == max(r["retry_index"] for r in rows),
            "retry index",
        )
        for split, group_counts in stats.items():
            if split == "all" or selected["task_name"] in fixed[split]:
                group_counts.update(
                    {
                        "selected": 1,
                        "with_earlier_rows": int(len(rows) > 1),
                        "earlier_rows": len(rows) - 1,
                    }
                )
    return {
        "all_rows": len(all_rows),
        "matched_published": len(primary),
        "all_selected_attempt_one": True,
        "all_selected_max_retry_index": True,
        "counts": {k: dict(v) for k, v in stats.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    client = ReadOnly(args.raw).anonymous()
    output = {}
    for model, (filename, pin, job, *unused) in MODELS.items():
        submission = (args.raw / filename).read_bytes()
        check(digest(submission) == pin, "submission differs")
        primary = json.loads((args.raw / "jobs" / (job + ".json")).read_bytes())[
            "items"
        ]
        check(
            len(primary) == 330
            and {x["id"] for x in primary} == set(json.loads(submission)["trials"]),
            "submission IDs",
        )
        blob = client.get(
            PUBLIC + "/rest/v1/rpc/get_job_trials",
            "attempts/" + job,
            {"p_job_ids": [job], "p_page": 1, "p_page_size": 500, "p_attempts": "all"},
        )
        data = json.loads(blob)
        check(
            data["total_pages"] == 1 and data["total"] == len(data["items"]),
            "retry pagination",
        )
        output[model] = summarize(primary, data["items"], model)
    result = (encoded(output) + "\n").encode()
    write_once(args.raw / "retries.json", result)
    if (HERE / "retries.json").exists():
        check(
            result == (HERE / "retries.json").read_bytes(), "retry projection differs"
        )
    print(
        "checked",
        len(output),
        "jobs",
        sum(r["all_rows"] for r in output.values()),
        "trial records",
    )


if __name__ == "__main__":
    main()
