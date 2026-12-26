"""Development-only exploration before the grouping protocol. No test selector."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from audit import (
    SYSTEMS,
    calls,
    category,
    discard,
    entries,
    evidence,
    read_ids,
    results,
)


def exploratory(root):
    out = {k: Counter() for k in ("S", "O")}
    labels = {SYSTEMS[k]: k for k in out}
    for job, meta in read_ids("dev"):
        model = job["model_name"]
        if model not in labels or category(job, meta) != "consistent":
            continue
        c = out[labels[model]]
        blob = (root / "atif" / "dev" / model / (job["id"] + ".json")).read_bytes()
        assert sha256(blob).hexdigest() == meta["sha256"]
        steps = json.loads(blob, object_hook=discard)["steps"]
        for i, step in enumerate(steps):
            if step.get("source") != "agent":
                continue
            obs = entries(step)
            prev = [r.get("content") for r in results(steps[i - 1])] if i else []
            prev = [s for s in prev if isinstance(s, str)]
            n = 0
            for t in calls(step):
                if t.get("function_name") != "Read":
                    continue
                info = evidence(obs.get(t["tool_call_id"]) or {})[2]
                if info.get("type") != "text":
                    continue
                n += 1
                lines = [x for x in info["file"]["content"].splitlines() if x.strip()]
                c["text"] += 1
                if lines:
                    c["has_nonblank"] += 1
                    c["contained_anywhere"] += any(
                        all(x in s for x in lines) for s in prev
                    )
            if n > 1 and n == len(calls(step)):
                c["pure_steps"] += 1
                c["pure_reads"] += n
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    print(json.dumps(exploratory(args.root), sort_keys=True, indent=2))
