"""Verify journals, remove program text and bind choices before scoring."""

import argparse
import json
from pathlib import Path

from online import PHASES, digest, encode, file_digest, rows

HERE = Path(__file__).resolve().parent
SIZES = ("7", "4")


def verify_raw(root, size):
    folder = root / size
    phases, receipts = {}, {}
    previous_end = 0
    for phase in PHASES:
        log = folder / (phase + ".jsonl")
        raw = folder / (phase + "-calls.jsonl")
        info = json.loads((folder / (phase + ".json")).read_text())
        assert file_digest(log) == info["digest"]
        assert file_digest(raw) == info["log_digest"]
        assert previous_end <= info["start_ns"] <= info["end_ns"]
        previous_end = info["end_ns"]
        decisions, calls = rows(log), rows(raw)
        assert len(decisions) == info["starts"] and len(calls) == info["calls"]
        assert len({v["id"] for v in decisions}) == len(decisions)
        selected = [v for v in decisions if v["model"] is not None]
        for event, raw_call in zip(selected, calls, strict=True):
            m = event["model"]
            assert {"id": event["id"], "text": m["raw"], **m["call"]} == raw_call
            assert digest(m["raw"]) == raw_call["answer_sha"]
            assert digest(m["text"]) == m["sha"]
        phases[phase] = decisions
        receipts[phase] = info
    from checkpoint import signature

    routes = folder / "routes.jsonl"
    assert file_digest(routes) == receipts["first"]["routes_digest"]
    assert rows(routes) == [
        dict(r, model=None) for r in phases["first"] if r["model"] is not None
    ]
    receipts["startup"] = rows(folder / "startup.jsonl")
    assert receipts["startup"] and all(
        t["model"] == signature(size) for t in receipts["startup"]
    )
    budget = {v["id"]: v["model"] for v in phases["budget"]}
    shadow = {v["id"]: v["model"] for v in phases["shadow"]}
    assert all(value is not None for value in (*budget.values(), *shadow.values()))
    initial = phases["first"]
    missing = [r["id"] for r in initial if not r["model"]]
    failed = [r["id"] for r in initial if r["model"] and not r["model"]["green"]]
    assert missing == list(shadow)
    assert failed[: len(missing)] == list(budget)
    combined = []
    for v in initial:
        assert digest(v["source_pick"]) == v["search"]["sha"]
        s, c = v["search"], v["confirm"]
        gate = (
            s["n"] == 1
            and not s["timeouts"]
            and not s["aborted"]
            and not s["worker_timeout"]
        )
        assert gate == (c is not None)
        if c:
            assert digest(c["text"]) == c["sha"]
            assert c["same"] == bool(
                c["text"] and c["text"].rstrip() == v["source_pick"].rstrip()
            )
        assert (v["model"] is None) == bool(gate and c["green"] and c["same"])
        combined.append(
            dict(**v, shadow=shadow.get(v["id"]), budget=budget.get(v["id"]))
        )
    return combined, receipts


def public(row):
    # Independent audit results go into a different file keyed by ID and hash.
    out = {k: row[k] for k in ("id", "search")}
    for phase in ("confirm", "model", "budget", "shadow"):
        obj = row[phase]
        out[phase] = None
        if obj:
            out[phase] = {k: v for k, v in obj.items() if k not in ("raw", "text")}
    return out


def summarize(size, data, receipts):
    manifest = json.loads((HERE / "membership.json").read_text())
    assert [r["id"] for r in data] == [r[0] for r in manifest["items"]]
    return {
        "size": size,
        "tasks": manifest["tasks_sha"],
        "starts": len(data),
        "decisions": digest(encode(data)),
        "receipts": receipts,
    }


def assemble(root):
    manifest = json.loads((HERE / "membership.json").read_text())
    assert file_digest(root / "tasks.jsonl") == manifest["tasks_sha"]
    full, commits = {}, {}
    for size in SIZES:
        full[size], receipts = verify_raw(root, size)
        data = list(map(public, full[size]))
        commits[size] = summarize(size, data, receipts)
    for left, right in zip(*full.values(), strict=True):
        for k in ("id", "search", "confirm", "source_pick"):
            assert left[k] == right[k]
    return commits, full


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.destination.mkdir(exist_ok=True, parents=True)
    frozen, complete = assemble(args.root)
    for size in SIZES:
        rows_out = args.destination / f"decisions-{size}.jsonl"
        with rows_out.open("x") as f:
            for value in complete[size]:
                print(encode(public(value)), file=f)
    with (args.destination / "choices.json").open("x") as f:
        print(json.dumps(frozen, indent=2, sort_keys=True), file=f)
    print(
        "Recorded pre-audit decisions", file_digest(args.destination / "choices.json")
    )
