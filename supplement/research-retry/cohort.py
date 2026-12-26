"""Create retry prompts from committed first replies and visible checks only."""

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from random import Random

from repeat import HERE, digest

GATE = HERE.parent / "research-gate"
sys.path.insert(0, str(GATE))
from commitments import assemble
from online import encode, file_digest, rows, run

CHANGE = " Your corrected program must differ from the previous code."
SEED = "repeat-feedback-261220/"
TRANSFER = 24  # See ../research-draft/resources.md.
SIZES = ("7", "4")
ARMS = {"7": ("ordinary", "verify", "change"), "4": ("ordinary", "verify")}


@dataclass(frozen=True)
class Case:
    key: int
    original: dict
    shadow: bool
    overlap: bool


def frozen():
    for filename in ("engineering.sha256", "live.sha256"):
        for line in (HERE / filename).read_text().splitlines():
            sha, name = line.split()
            assert file_digest(HERE / name) == sha, name
    margin = json.loads((HERE / "margin.json").read_text())["threshold"]
    assert type(margin) in (int, float) and margin >= 0
    return margin


def cases(entries, size):
    offered = []
    for e in entries:
        response = e["model"] or e["shadow"]
        assert bool(e["model"]) != bool(e["shadow"])
        if not response["green"]:
            offered.append(
                Case(e["id"], response, bool(e["shadow"]), bool(e["budget"]))
            )
    assert len({r.key for r in offered}) == len(offered)
    offered.sort(key=lambda r: digest(SEED + "order/" + size + "/" + str(r.key)))
    return offered if size == "7" else offered[:TRANSFER]


def order(key, size):
    methods = list(ARMS[size])
    Random(SEED + "method/" + size + "/" + str(key)).shuffle(methods)
    return methods


def dialog(messages, arm):
    if arm == "change":
        return [
            *messages[:-1],
            dict(messages[-1], content=messages[-1]["content"] + CHANGE),
        ]
    if arm not in ("ordinary", "verify"):
        raise ValueError(arm)
    return messages


def generate(task, c):
    from generate import prompt
    from retry import ASK

    original = c.original
    assert task["id"] == c.key
    assert not original["green"]
    assert digest(original["raw"]) == original["call"]["answer_sha"]
    assert digest(original["text"]) == original["sha"]
    feedback = run("feedback", task, original["text"])
    messages = prompt(task, "rewrite") + [
        {"role": "assistant", "content": original["raw"]},
        {"role": "user", "content": feedback["note"] + ASK},
    ]
    return {
        "id": c.key,
        "before_sha": original["call"]["answer_sha"],
        "messages": messages,
        "messages_sha": digest(encode(messages)),
        "shadow": c.shadow,
        "overlap": c.overlap,
        "feedback_ms": feedback["wall_ms"],
    }


def projection(r):
    return {k: v for k, v in r.items() if k != "messages"}


def validate(entry, c):
    assert entry["id"] == c.key
    assert entry["before_sha"] == c.original["call"]["answer_sha"]
    assert entry["shadow"] == c.shadow and entry["overlap"] == c.overlap
    assert entry["feedback_ms"] > 0
    assert len(entry["messages_sha"]) == 64
    if "messages" in entry:
        messages = entry["messages"]
        assert [r["role"] for r in messages] == ["system", "user", "assistant", "user"]
        assert digest(encode(messages)) == entry["messages_sha"]
        assert digest(messages[-2]["content"]) == entry["before_sha"]


def public_cases(size):
    from commitments import summarize

    prior = json.loads((GATE / "choices.json").read_text())[size]
    data = rows(GATE / f"decisions-{size}.jsonl")
    assert summarize(size, data, prior["receipts"]) == prior
    return cases(data, size)


def packets(root, size):
    entries = rows(root / f"feedback-{size}.jsonl")
    assert len(entries) > 0
    for c, e in zip(public_cases(size), entries, strict=True):
        validate(e, c)
    return entries


def prepare(root, dest):
    frozen()
    committed, data = assemble(root)
    assert committed == json.loads((GATE / "choices.json").read_text())
    tasks = {x["id"]: x for x in rows(root / "tasks.jsonl")}
    dest.mkdir(parents=True, exist_ok=True)
    for size in SIZES:
        path = dest / f"feedback-{size}.jsonl"
        already = rows(path) if path.exists() else []
        cohort = cases(data[size], size)
        assert len(already) <= len(cohort)
        with path.open("a") as stream:
            for i, c in enumerate(cohort):
                if i < len(already):
                    validate(already[i], c)
                    continue
                item = generate(tasks[c.key], c)
                validate(item, c)
                print(encode(item), file=stream, flush=True)
        checked = packets(dest, size)
        print("Prepared", size, len(checked), "retry problems", file_digest(path))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gate", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    prepare(a.gate, a.out)
