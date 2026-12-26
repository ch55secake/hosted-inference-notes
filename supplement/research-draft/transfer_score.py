"""Recount the external transfer results from anonymous issue-level integers."""

import json
from collections import Counter
from archive_score import HERE, verify

KEYS = (
    "assistant",
    "eligible",
    "same_tool",
    "match",
    "prose",
    "reasoning",
    "both",
    "neither",
    "only_absolute",
    "only_base",
)


def tally():
    verify("transfer.sha256")
    sizes = {"smith": 10356, "openhands": 2500, "sweagent": 2500}
    earlier = json.loads(
        (HERE.parent / "research-toolrounds" / "replication.json").read_text()
    )
    result = {k: Counter() for k in sizes}
    for line in (HERE / "external.jsonl").read_text().splitlines():
        agent, *fields = json.loads(line)
        counts = dict(zip(KEYS, fields, strict=True))
        assert all(type(c) is int and c >= 0 for c in fields)
        a, e, s, m, p, t, b, n, absolute, base = fields
        assert a >= e >= s >= m + absolute + base
        assert max(p, t, n) <= m and b <= min(p, t) and n + p + t - b == m
        result[agent].update(counts)
        result[agent].update(runs=1, with_trigger=int(e > 0), with_match=int(m > 0))
    for agent, num in sizes.items():
        ref = earlier[agent if agent == "smith" else "recent_" + agent]
        c = result[agent]
        assert c["runs"] == num and c["assistant"] == ref["assistant"]
    return result


if __name__ == "__main__":
    print(json.dumps(tally(), sort_keys=True, indent=2))
