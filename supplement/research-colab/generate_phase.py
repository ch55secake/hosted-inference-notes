"""Serial generation on a prompt-only batch. No program execution or grading."""

import argparse
import json
import os
import sys
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns, time_ns

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "research-address"))
sys.path.insert(0, str(ROOT / "research-splice"))
from checkpoint import verify_snapshot


def digest(text):
    return sha256(text.encode()).hexdigest()


def read(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def put(path, item, mode="a"):
    with path.open(mode) as f:
        print(
            json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False),
            file=f,
        )


def collect(args):
    os.environ["HF_HUB_OFFLINE"] = "1"
    from generate import call, load, prompt

    assert __debug__
    assert sha(args.source) == args.fingerprint
    inputs = read(args.source)
    assert len(inputs) == len({q["id"] for q in inputs})
    signature = verify_snapshot(args.model, args.size)
    args.folder.mkdir(parents=True, exist_ok=args.resume)
    raw = args.folder / "calls.jsonl"
    receipt = args.folder / "receipt.json"
    start = args.folder / "start.json"
    tag = {"source": args.fingerprint, "size": args.size, "model": signature}
    if start.exists():
        assert args.resume and not receipt.exists()
        info = json.loads(start.read_text())
        assert all(info[k] == v for k, v in tag.items())
    else:
        info = dict(tag, start_ns=time_ns())
        put(start, info, "x")
    raw.touch(exist_ok=args.resume)
    past = read(raw)
    assert len(past) <= len(inputs)
    clock = perf_counter_ns()
    model, tok = load(str(args.model.resolve()))
    toy = {
        "goal": "Print the sum of two integers on one line.",
        "examples": [("1 2", "3")],
        "source": "a,b=map(int,input().split())\nprint(a-b)\n",
    }
    for _ in range(2):
        call(model, tok, prompt(toy, "rewrite"), 64)
    startup = {"model": signature, "ms": round((perf_counter_ns() - clock) / 1e6, 3)}
    put(args.folder / "startup.jsonl", startup)
    print("Ready", args.size, len(inputs), "prompts", flush=True)
    for i, item in enumerate(inputs):
        assert set(item) == {"id", "messages", "prompt_sha", "feedback_ms"}
        rendered = tok.apply_chat_template(
            item["messages"], tokenize=False, add_generation_prompt=True
        )
        assert digest(rendered) == item["prompt_sha"]
        if i < len(past):
            entry = past[i]
        else:
            beginning = time_ns()
            answer = call(model, tok, item["messages"], 512)
            entry = dict(
                id=item["id"],
                start_ns=beginning,
                end_ns=time_ns(),
                feedback_ms=item["feedback_ms"],
                **answer,
            )
        assert entry["id"] == item["id"]
        assert (
            entry["answer_sha"] == digest(entry["text"])
            and entry["prompt_sha"] == item["prompt_sha"]
        )
        assert entry["feedback_ms"] == item["feedback_ms"]
        if i >= len(past):
            put(raw, entry)
        if (i + 1) % 12 == 0 or i + 1 == len(inputs):
            print(
                args.size,
                i + 1,
                "of",
                len(inputs),
                "calls",
                round((perf_counter_ns() - clock) / 1e9, 1),
                "s",
                flush=True,
            )
    assert len(read(raw)) == len(inputs)
    info.update(
        end_ns=time_ns(),
        log_digest=sha(raw),
        calls=len(inputs),
        resumed=args.resume,
        startup=read(args.folder / "startup.jsonl"),
    )
    put(receipt, info, "x")
    print("Closed", sha(raw), sha(receipt), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("fingerprint")
    p.add_argument("model", type=Path)
    p.add_argument("size", choices=("7", "4"))
    p.add_argument("folder", type=Path)
    p.add_argument("--resume", action="store_true")
    collect(p.parse_args())
