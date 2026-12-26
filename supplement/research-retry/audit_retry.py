"""Run the reserved checks after freezing all choices and raw output journals."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from cohort import GATE, SIZES, frozen
from paired import marker
from repeat import HERE, digest
from select_replies import assemble_release, payload, validate_public

# isort: split
from audit import repeat
from online import encode, file_digest, rows, run


def decisions(size):
    frozen()
    seals = json.loads((HERE / "choices.json").read_text())
    assert set(seals) == set(SIZES)
    spec = seals[size]
    source = HERE / f"decisions-{size}.jsonl"
    assert file_digest(source) == spec["decisions_sha"]
    assert file_digest(GATE / source.name) == spec["gate_sha"]
    assert file_digest(HERE / "live.sha256") == spec["live_sha"]
    data = rows(source)
    assert size == spec["size"] and len(data) == spec["n"] > 0
    validate_public(data, size)
    attempts = []
    i = 0
    for item in data:
        for r in item["trials"]:
            m = marker(i, item, r["arm"], size, r["threshold"])
            attempts.extend([m] * r["attempts"])
            i += 1
    assert sha256(payload(attempts)).hexdigest() == spec["launches_sha"]
    return data


def selected_programs(choice):
    programs = list(choice["visible"].values())
    programs.extend(r["confirm"] for r in choice["edits"].values() if r["use"])
    for p in programs:
        assert digest(p["text"]) == p["sha"]
    return {p["sha"]: p["text"] for p in programs}


def selected_hashes(record):
    result = {s["sha"] for s in record["visible"].values()}
    result.update(r["confirm"]["sha"] for r in record["edits"].values() if r["use"])
    return result


def grade(args):
    task, label, choice = args
    assert task["id"] == label["id"] == choice["id"]
    displayed = {tuple(x.split()) for x, _ in task["examples"]}
    unseen = {tuple(x.split()) for x, _ in label["tests"]}
    assert len(displayed) == 4 and len(unseen) == len(label["tests"]) >= 8
    assert not displayed & unseen
    programs = selected_programs(choice)
    primary = run("audit", label, programs)
    assert primary["blind_n"] == len(unseen)
    extra = repeat(task, label, programs)
    assert set(primary["outcomes"]) == set(extra) == set(programs)
    return {
        "id": task["id"],
        "n": len(unseen),
        "reserved": primary["outcomes"],
        "recheck": extra,
    }


def verify_files(work):
    seals = json.loads((HERE / "choices.json").read_text())
    prepared = {}
    for size in SIZES:
        data = decisions(size)
        spec = seals[size]
        for name in ("feedback", "launches", "selected", "trials"):
            assert file_digest(work / f"{name}-{size}.jsonl") == spec[name + "_sha"]
        public, choices = assemble_release(work, size)
        assert (
            public == data
            and sha256(payload(public)).hexdigest() == spec["decisions_sha"]
        )
        for r, original in zip(data, choices, strict=True):
            assert selected_hashes(r) == set(selected_programs(original))
        prepared[size] = choices
    return prepared


def main(work, gate, destination):
    chosen = verify_files(work)
    membership = json.loads((GATE / "membership.json").read_text())
    for name in ("tasks", "labels"):
        assert file_digest(gate / (name + ".jsonl")) == membership[name + "_sha"]
    tasks = {r["id"]: r for r in rows(gate / "tasks.jsonl")}
    labels = {r["id"]: r for r in rows(gate / "labels.jsonl")}
    destination.mkdir(exist_ok=True, parents=True)
    for size in SIZES:
        dest = destination / f"grades-{size}.jsonl"
        if dest.exists():
            raise FileExistsError(dest)
        jobs = [(tasks[r["id"]], labels[r["id"]], r) for r in chosen[size]]
        with ThreadPoolExecutor(2) as pool:
            reports = list(pool.map(grade, jobs))
        with dest.open("x") as f:
            for result in reports:
                print(encode(result), file=f)
        print(
            size,
            len(reports),
            "cases",
            sum(x["n"] for x in reports),
            "reserved examples",
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("gate", type=Path)
    p.add_argument("out", type=Path)
    opts = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    main(opts.work, opts.gate, opts.out)
