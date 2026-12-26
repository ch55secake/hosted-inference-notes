"""Confirm the public archive and project the selected trial counters only."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

from sources import (
    ARMS,
    FIELD,
    HERE,
    INDEX,
    check,
    extract,
    hf,
    ids,
    original,
    serialize,
    sha,
)

PINS = {
    "protocol.md": "df8b13028e3b64b4640e3d44697ac65ea1128ca36dc2381b5d404c1710a72655",
    "sources.py": "c01d3693c953a1ab8ccc55f6b01a8874b20669ae5c183eb255806b0cda89b8ed",
}
DESIGN = "7cb43e1db8b134234125a5677469fed776535ae1b3d3e05be3e5eb0745973993"
NUMERIC = ("turns", "input", "output", "cacheRead", "cacheWrite", "tokens")
TOOLS = {
    "Agent",
    "Bash",
    "Edit",
    "Glob",
    "Grep",
    "Monitor",
    "Read",
    "TaskStop",
    "ToolSearch",
    "Write",
}


def frozen():
    for name, d in PINS.items():
        check(sha((HERE / name).read_bytes()) == d, "modified protocol")
    ids()


def observations(blob, source=None):
    design = extract(blob, source)
    out = {}
    tasks = set(ids())
    for line in blob.splitlines():
        tags = {k.decode(): v.decode() for k, v in FIELD.findall(line)}
        if tags.get("task") not in tasks or tags.get("arm") not in ARMS:
            continue
        s = source or tags.get("source")
        if s not in INDEX:
            continue
        r = json.loads(line, parse_float=Decimal)
        key = (s, r["task"], r["pair"], r["arm"])
        check(key in design and key not in out, "duplicate observation")
        calls = r["calls"] if source else json.loads(r["calls"])
        check(
            type(calls) is dict
            and set(calls) <= TOOLS
            and all(isinstance(n, int) and n >= 0 for n in calls.values()),
            "invalid per-tool counts",
        )
        check(
            r["of"] == 1 and type(r["passed"]) is int and r["passed"] in (0, 1),
            "grade is not binary",
        )
        check(r["overhead"] == 0, "unexpected extra charge")
        check(all(type(r[k]) is int and r[k] >= 0 for k in NUMERIC), "invalid measurement")
        check(r["tokens"] == sum(r[k] for k in NUMERIC[1:-1]), "token checksum")
        cost = Decimal(r["cost"])
        check(cost.is_finite() and cost >= 0, "invalid list charge")
        for k in ("seconds", "tools"):
            check(Decimal(r[k]).is_finite() and r[k] >= 0, "invalid supporting field")
        out[key] = {
            "numbers": (r["passed"], sum(calls.values()), *(r[k] for k in NUMERIC), cost),
            "tool_totals": calls,
            "seconds": r["seconds"],
            "tools": r["tools"],
        }
    check(design.keys() == out.keys(), "missing observation")
    return design, out


def project():
    frozen()
    design, values = observations(hf())
    check(len(design) == 759 and sha(serialize(design)) == DESIGN, "wrong filtered membership")
    for source in INDEX:
        info, obs = observations(original(source), source)
        check(info == {k: v for k, v in design.items() if k[0] == source}, "source keys")
        mismatch = Counter()
        for key in info:
            a, b = obs[key], values[key]
            for i, (x, y) in enumerate(zip(a["numbers"], b["numbers"], strict=True)):
                mismatch[str(i)] += x != y
            for field in ("tool_totals", "seconds", "tools"):
                mismatch[field] += a[field] != b[field]
        check(
            not sum(mismatch.values()),
            "source data discrepancy in " + source + ": " + str(dict(mismatch)),
        )
    rows = []
    for key in design:
        s, t, p, arm, _, order, folder, _, _ = design[key]
        numbers = values[key]["numbers"]
        rows.append(
            [
                list(INDEX).index(s),
                ids().index(t),
                p,
                ARMS.index(arm),
                order,
                folder,
                *numbers[:-1],
                str(numbers[-1]),
            ]
        )
    return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", type=Path, required=True)
    root = parser.parse_args().fetch
    check(root.resolve() != HERE, "use a separate cache")
    data = project()
    path = root / "trials.jsonl"
    if path.exists():
        check(path.read_bytes() == data, "projection mismatch")
    else:
        root.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(len(data.splitlines()), "selected records", sha(data))
