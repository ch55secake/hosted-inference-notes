"""Bind decisions before grading. Reconstruct this commitment from released ledgers."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from experiment import rows

HERE = Path(__file__).resolve().parent


def text_digest(s):
    return sha256(s.encode()).hexdigest() if s is not None else None


def from_choices(folder, pilot):
    first = rows(folder / "chosen.jsonl")
    edits = rows(folder / "neighbors.jsonl")
    more = [] if pilot else rows(folder / "second.jsonl")
    assert [r["id"] for r in more] == (
        [] if pilot else [r["id"] for r in first if not r["meta"]["rewrite"]["green"]]
    )
    by = {r["id"]: r for r in more}
    for r, m in zip(first, edits, strict=True):
        key = r["id"]
        assert key == m["id"]
        for arm in (r, m):
            for strategy, text in arm["picks"].items():
                assert text_digest(text) == arm["meta"][strategy]["sha"]
        if key in by:
            second = by[key]
            assert text_digest(second["text"]) == second["meta"]["sha"]
            r["meta"]["retry"] = second["meta"]
            r["calls"]["retry"] = second["call"]
        r["local"] = m["meta"]
        yield r


def project(item):
    # Deliberately project out all later grades and all source text.
    return {
        "id": item["id"],
        "model": item["calls"],
        "proposals": {
            k: [v["sha"], v["green"], v["valid"]] for k, v in item["meta"].items()
        },
        "local": {k: [v["sha"], v["n"], v["labels"]] for k, v in item["local"].items()},
    }


def seal(part, data):
    identifier = "dev" if part == "pilot" else part
    inventory = json.loads((HERE / "membership.json").read_text())[identifier]
    records = [project(r) for r in data]
    assert [r["id"] for r in records] == [item[0] for item in inventory["items"]]
    body = json.dumps(records, separators=(",", ":"), sort_keys=True, allow_nan=False)
    return {
        "choices_sha256": text_digest(body),
        "starts": len(records),
        "calls": sum(len(r["model"]) for r in records),
        "task_sha256": inventory["tasks_sha"],
    }


def compute(folder=None, pilot=False):
    out = {}
    for part in ("pilot",) if pilot else ("test", "he"):
        if folder is None:
            inputs = rows(HERE / (part + ".jsonl"))
        else:
            inputs = from_choices(folder / ("dev" if pilot else part), pilot)
        out[part] = seal(part, inputs)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, metavar="RUN_DIRECTORY")
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    print(json.dumps(compute(args.before, args.pilot), indent=2, sort_keys=True))
