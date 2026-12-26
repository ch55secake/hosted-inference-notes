"""Make decisions with visible checks only. No reserved tests or model access."""

import argparse
import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

from cohort import (
    ARMS,
    GATE,
    SIZES,
    frozen,
    packets,
    projection,
    public_cases,
    validate,
)
from paired import check_attempts, fingerprint, trials, validate_trial
from repeat import HERE, digest

# isort: split
from edits import unfence
from online import checked, encode, file_digest, record, rows

WORKER = HERE / "variants.py"
RULES = ("token", "tree")


def first_pass(task, rule, data):
    start = perf_counter_ns()
    try:
        worker = subprocess.run(
            [sys.executable, "-I", "-B", str(WORKER)],
            input=json.dumps([task, rule, data]).encode(),
            capture_output=True,
            timeout=1,
            env={},
            check=True,
        )
        candidate, report = json.loads(worker.stdout)
        report["worker_timeout"] = False
    except subprocess.TimeoutExpired:
        candidate = None
        report = {
            "examined": 0,
            "runs": 0,
            "timeouts": 0,
            "aborted": True,
            "worker_timeout": True,
            "picked": None,
            "sha": None,
        }
    report["wall_ms"] = (perf_counter_ns() - start) / 1e6
    assert report["sha"] == (digest(candidate) if candidate is not None else None)
    return candidate, report


def token_search(task, proposals):
    return first_pass(task, "token", [x["text"] for x in proposals])


def tree_search(task, program):
    return first_pass(task, "tree", program)


def choose(task, batch, checker=checked, substitute=token_search, tree=tree_search):
    decisions = {}
    cached = {}
    for trial in batch:
        answer = trial["text"]
        if answer not in cached:
            cached[answer] = checker(task, answer)
        decisions[trial["arm"]] = cached[answer]
    verified = next(x for x in batch if x["arm"] == "verify")
    edits = {}
    if verified["accepted"] and not decisions["verify"]["green"]:
        for label in RULES:
            if label == "token":
                program, notes = substitute(task, verified["variants"])
            else:
                program, notes = tree(task, decisions["verify"]["text"])
            assert notes["sha"] == (digest(program) if program is not None else None)
            if program is not None:
                final = checker(task, program)
            else:
                final = None
            notes["confirm"] = final
            notes["use"] = bool(
                final and final["green"] and final["sha"] == notes["sha"]
            )
            edits[label] = notes
    return {
        "id": task["id"],
        "visible": decisions,
        "edits": edits,
        "trials_sha": digest(encode(batch)),
    }


def groups(work, size):
    limit = frozen()
    messages = packets(work, size)
    raw = rows(work / f"trials-{size}.jsonl")
    check_attempts(
        work / f"launches-{size}.jsonl", list(trials(messages, size)), raw, size, limit
    )
    block = []
    for (item, arm), r in zip(trials(messages, size), raw, strict=True):
        validate_trial(r, item, arm, size, limit)
        assert r["token_sha"] == fingerprint(r["ids"]) and len(r["ids"]) == r["output"]
        assert r["answer_sha"] == digest(r["text"])
        block.append(r)
        if len(block) == len(ARMS[size]):
            assert len({x["id"] for x in block}) == 1
            yield item, block
            block = []
    assert not block


def choose_all(gate, work, size):
    assert (
        file_digest(gate / "tasks.jsonl")
        == json.loads((GATE / "membership.json").read_text())["tasks_sha"]
    )
    tasks = {t["id"]: t for t in rows(gate / "tasks.jsonl")}
    path = work / f"selected-{size}.jsonl"
    past = rows(path) if path.exists() else []
    n = 0
    for item, batch in groups(work, size):
        task = tasks[item["id"]]
        if n < len(past):
            previous = past[n]
            assert previous["id"] == task["id"] and previous["trials_sha"] == digest(
                encode(batch)
            )
        else:
            result = choose(task, batch)
            record(path, result)
        n += 1
        if n % 32 == 0:
            print("Visible checks", size, n, flush=True)
    assert n == len(rows(path))
    print("Selections recorded", size, n, file_digest(path))


def public_trial(r):
    summary = {
        k: r[k]
        for k in (
            "arm",
            "attempts",
            "id",
            "input",
            "output",
            "prompt_sha",
            "token_sha",
            "answer_sha",
            "block",
            "stopped",
            "accepted",
            "pre_ns",
            "decode_ns",
            "verify_ns",
            "total_ns",
            "edit_ns",
            "snapshot",
            "messages_sha",
            "threshold",
        )
    }
    summary["variants"] = [
        {k: x[k] for k in ("position", "gap", "sha")} for x in r["variants"]
    ]
    return summary


def public_verdict(c):
    if c is None:
        return None
    assert digest(c["text"]) == c["sha"]
    return {k: c[k] for k in ("check_ms", "sha", "green", "valid")}


def project(item, batch, decision):
    assert decision["id"] == item["id"] and decision["trials_sha"] == digest(
        encode(batch)
    )
    for x in batch:
        assert unfence(x["text"]) == decision["visible"][x["arm"]]["text"]
    out = projection(item)
    out["trials"] = [public_trial(x) for x in batch]
    out["visible"] = {m: public_verdict(c) for m, c in decision["visible"].items()}
    out["edits"] = {}
    for label, e in decision["edits"].items():
        note = {
            k: e[k]
            for k in (
                "examined",
                "runs",
                "picked",
                "sha",
                "aborted",
                "timeouts",
                "worker_timeout",
                "wall_ms",
                "use",
            )
        }
        note["confirm"] = public_verdict(e["confirm"])
        out["edits"][label] = note
    return out


def check_visible(v):
    assert type(v["green"]) is bool and type(v["valid"]) is bool
    assert not v["green"] or v["valid"]
    assert len(v["sha"]) == 64 and v["check_ms"] > 0


def validate_record(entry, case, size, margin):
    validate(entry, case)
    key = entry["id"]
    arms = entry["trials"]
    assert set(entry["visible"]) == set(ARMS[size])
    seen = {}
    for (item, arm), r in zip(trials([entry], size), arms, strict=True):
        validate_trial(r, item, arm, size, margin)
        assert type(r["attempts"]) is int and r["attempts"] > 0
        v = entry["visible"][arm]
        check_visible(v)
        assert seen.setdefault(r["answer_sha"], v) == v
        assert r["id"] == key
    by = {r["arm"]: r for r in arms}
    a, b = by["ordinary"], by["verify"]
    assert (a["prompt_sha"], a["input"]) == (b["prompt_sha"], b["input"])
    if "change" in by:
        assert by["change"]["prompt_sha"] != a["prompt_sha"]
    expected = b["accepted"] and not entry["visible"]["verify"]["green"]
    assert set(entry["edits"]) == (set(RULES) if expected else set())
    for name, note in entry["edits"].items():
        assert (
            0 <= note["examined"] <= 192
            and 0 <= note["runs"] <= note["examined"]
            and note["wall_ms"] > 0
        )
        assert note["timeouts"] >= 0
        idx = note["picked"]
        if name == "token":
            assert note["runs"] <= note["examined"] <= len(b["variants"])
        c = note["confirm"]
        assert (idx is None) == (c is None) == (note["sha"] is None)
        if c:
            check_visible(c)
            assert 0 < idx == note["examined"] and not note["worker_timeout"]
            if name == "token":
                assert (
                    idx == note["examined"]
                    and note["sha"] == b["variants"][idx - 1]["sha"]
                )
        assert note["use"] is bool(c and c["green"] and c["sha"] == note["sha"])


def payload(data):
    return "".join(encode(r) + "\n" for r in data).encode()


def assemble_release(work, size):
    selected = rows(work / f"selected-{size}.jsonl")
    data = []
    for (item, batch), decision in zip(groups(work, size), selected, strict=True):
        data.append(project(item, batch, decision))
    validate_public(data, size)
    return data, selected


def validate_public(data, size):
    margin = frozen()
    for entry, c in zip(data, public_cases(size), strict=True):
        validate_record(entry, c, size, margin)


def seal(work, dest):
    dest.mkdir(parents=True, exist_ok=True)
    recordbook = {}
    for size in SIZES:
        data, _ = assemble_release(work, size)
        content = payload(data)
        with (dest / f"decisions-{size}.jsonl").open("xb") as stream:
            stream.write(content)
        recordbook[size] = {
            "size": size,
            "n": len(data),
            "decisions_sha": sha256(content).hexdigest(),
            "gate_sha": file_digest(GATE / f"decisions-{size}.jsonl"),
            "live_sha": file_digest(HERE / "live.sha256"),
            **{
                f"{key}_sha": file_digest(work / f"{key}-{size}.jsonl")
                for key in ("feedback", "launches", "trials", "selected")
            },
        }
    with (dest / "choices.json").open("x") as stream:
        print(json.dumps(recordbook, indent=2, sort_keys=True), file=stream)
    print("Committed", file_digest(dest / "choices.json"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    cmd = p.add_subparsers(dest="mode", required=True)
    v = cmd.add_parser("visible")
    v.add_argument("gate", type=Path)
    v.add_argument("size", choices=SIZES)
    bind = cmd.add_parser("seal")
    bind.add_argument("out", type=Path)
    a = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    if a.mode == "visible":
        choose_all(a.gate, a.work, a.size)
    else:
        seal(a.work, a.out)
