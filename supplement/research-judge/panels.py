"""Join fixed Astra cohorts, independently verified receipts and final grades."""

import argparse
import json
import re
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

import fetch
from fetch import HERE, MODEL, check
from receipts import LABELS, Status, atif, native

INDEX = "79524fbd6eefe05d7b875d7124d03ed7faa6ad6939ef1d1a1de78a5aec5abf53"
EARLIER = "f850ece58804dc7838df09d1caf132942426d9a7d56bbed38cb39ea8089b07ff"
GRADE = "052142ce9acadac765a64d6f1059faf5429dc7d8fcf2925a87ed6e762fd14e39"
PINS = "97fe30d5fe0001260a3a62e0cba156305897617a7208b129cc4e809e9a4974da"
JOB = "4b30c4e8-e97e-5c34-9e4f-05dfc27246f6"
FIXED = {
    "protocol.md": "8640db15a418d224e76e492048df6eccb3f51d0b2c0600c8d87e33dcc9b3c2e5",
    "transfer.md": "71fd8e671222b9eb6164cca6b5d157400a36ee9ab5d954bc46e08b5a2cade5d3",
    "fetch.py": "93f75d598f7ce2efc1c2e9d31010ea2fa832af4c6b6ea4ad07e76a49850e90e1",
    "cases.txt": fetch.SPLIT,
    "sessions.json": PINS,
}
LEDGERS = {
    "research-frontier/test.txt": "ece84f7dc1e86957835da9f2c4fd5e06a1d56cd47aa51af56f42e9363b61705f",
    "research-claude-bench/test.jsonl": "e5532e8f5a9932fd7b06d6721054e834e8442757b72c800fd0804b3f627dcd09",
    "research-claude-bench/test-details.jsonl": "d31cd8145826948fc47593ff50ae628e657579330d3f12f76552e6a3c47fa3e4",
    "research-frontier/identity-test.jsonl": "9ccda45d18a230d07e69b8a08ef3b3fc88362b36bf53b11c8c7488d7d053a9d7",
}


class Trial(NamedTuple):
    history: tuple[Status, ...]
    success: int
    usec: int
    strict: bool


def expect(blob, sha):
    check(sha256(blob).hexdigest() == sha, "input digest mismatch")
    return blob


def frozen():
    for path, digest in FIXED.items():
        expect((HERE / path).read_bytes(), digest)


def zero_labels(path):
    """Read either the original index or the independently pinned prior projection."""
    return project(path.read_bytes())


def project(data):
    if sha256(data).hexdigest() == GRADE:
        return {(c, t): (y, us) for c, t, y, us in json.loads(data)}
    prior = sha256(data).hexdigest() == EARLIER
    if not prior:
        expect(data, INDEX)
    cases = fetch.cases()
    out = {}
    for line in data.splitlines():
        if not re.search(rb'"model"\s*:\s*"gpt-6\.3-astra"', line):
            continue
        task = re.search(rb'"case"\s*:\s*"(case[0-9]{3})"', line)
        if not task or task[1].decode() not in cases:
            continue
        row = json.loads(line, parse_float=Decimal)
        check(row["case"] == task[1].decode() and row["model"] == MODEL, "ambiguous index row")
        check(
            row["requested_model"] in LABELS and row["resolved_model"] in LABELS,
            "unexpected requested or resolved model",
        )
        check(
            (row["harness"], row["harness_version"]) == ("Codex CLI", "codex-cli 0.166.0"),
            "unexpected CLI",
        )
        check(row["submitted"] is True, "unexpected submission flag")
        seconds = row["solve_seconds_decimal"] if prior else row["solve_seconds"]
        us = Decimal(seconds) * 10**6
        check(us.is_finite() and us >= 0 and us == int(us), "invalid solver time")
        check(row["reward"] in (0, 1), "nonbinary reward")
        key = (row["case"], row["attempt"])
        check(key not in out and type(row["attempt"]) is int, "duplicate or invalid slot")
        out[key] = (int(row["reward"]), int(us))
    check(set(out) == {(c, t) for c in cases for t in range(1, 4)}, "incomplete Zero2Repo panel")
    expect(compact(out), GRADE)
    return out


def compact(grade):
    rows = [[case, slot, *grade[case, slot]] for case in fetch.cases() for slot in (1, 2, 3)]
    return json.dumps(rows, separators=(",", ":")).encode() + b"\n"


def zero_panel(root, index):
    frozen()
    labels = zero_labels(index)
    pins = json.loads((HERE / "sessions.json").read_bytes())
    counts = Counter()
    sessions = set()
    data = []
    for case in fetch.cases():
        trials = []
        for slot in range(1, 4):
            raw = (root / "astra" / case / f"run-{slot}.jsonl").read_bytes()
            size, pin = pins[case][slot - 1]
            check(len(raw) == size, "incorrect native length")
            history, strict, session = native(expect(raw, pin), counts)
            check(session not in sessions, "duplicate native session")
            sessions.add(session)
            trials.append(Trial(history, *labels[case, slot], strict))
        data.append(trials)
    check(
        counts["all_results"] == counts["exec_command"] + counts["write_stdin"] == 4652,
        "incomplete native shell extraction",
    )
    return data, dict(counts)


def jobs():
    """Use only selected Astra UUIDs for all further joins."""

    def raw(path):
        return expect((HERE.parent / path).read_bytes(), LEDGERS[path])

    keys = raw("research-frontier/test.txt").decode().splitlines()
    check(len(keys) == len(set(keys)) == 40, "invalid Terminal-Bench labels")
    out = {k: {} for k in keys}
    ids = set()
    for line in raw("research-claude-bench/test.jsonl").splitlines():
        if not re.search(rb'"model_name"\s*:\s*"gpt-6\.3-astra"', line):
            continue
        row = json.loads(line)
        check(
            row["model_name"] == MODEL
            and row["model_provider"] == "openai"
            and row["job_id"] == JOB,
            "ambiguous job",
        )
        check(
            row["agent_name"] == "codex"
            and row["agent_version"] == "0.177.1"
            and row["reasoning_effort"] == "max",
            "unexpected harness",
        )
        uid = row["id"]
        task = row["task_name"]
        slot = row["trial_rank"]
        check(
            row["split"] == "test" and task in out and uid not in ids and slot not in out[task],
            "invalid slot",
        )
        ids.add(uid)
        out[task][slot] = row
    check(
        len(ids) == 200 and all(set(g) == set(range(5)) for g in out.values()),
        "incomplete Terminal-Bench panel",
    )

    def select(path):
        rows = {}
        for line in raw(path).splitlines():
            tag = re.search(rb'"id"\s*:\s*"([0-9a-f-]{36})"', line)
            if tag and tag[1].decode() in ids:
                d = json.loads(line)
                check(d["id"] == tag[1].decode() and d["id"] not in rows, "ambiguous trial")
                rows[d["id"]] = d
        check(rows.keys() == ids, "missing detail")
        return rows

    details = select("research-claude-bench/test-details.jsonl")
    identities = select("research-frontier/identity-test.jsonl")
    for group in out.values():
        refs = set()
        for row in group.values():
            d = details[row["id"]]
            refs.add(d["task_ref"])
            check(
                row["reward"] in (0, 1) and row["reward"] == d["grade"] == d["job_eval_reward"],
                "grade conflict",
            )
            check(
                type(d["agent_execution_us"]) is int and d["agent_execution_us"] >= 0,
                "invalid solver time",
            )
        check(len(refs) == 1 and all(refs), "inconsistent task reference")
    return out, details, identities


def terminal_panel(root):
    frozen()
    tasks, detail, ident = jobs()
    counts = Counter()
    sessions = set()
    data = []
    for group in tasks.values():
        trials = []
        for rank in range(5):
            row = group[rank]
            uid = row["id"]
            raw = (root / "atif" / "test" / MODEL / (uid + ".json")).read_bytes()
            history, strict, session = atif(expect(raw, ident[uid]["sha256"]), ident[uid], counts)
            check(session not in sessions, "duplicate ATIF session")
            sessions.add(session)
            trials.append(
                Trial(history, int(row["reward"]), detail[uid]["agent_execution_us"], strict)
            )
        data.append(trials)
    return data, dict(counts)


def fetch_index(root):
    """Verify the public index in memory. Save only 150 selected numeric observations."""
    frozen()
    check(
        HERE != root.resolve() and HERE not in root.resolve().parents,
        "cache outside code directory",
    )
    path = root / "grades.json"
    if not path.exists():
        blob = expect(fetch.get(fetch.BASE + "runs.jsonl", 10_000_000), INDEX)
        root.mkdir(parents=True, exist_ok=True)
        path.write_bytes(expect(compact(project(blob)), GRADE))
    print(len(zero_labels(path)), "Astra grades verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch-index", type=Path, required=True)
    fetch_index(p.parse_args().fetch_index)
