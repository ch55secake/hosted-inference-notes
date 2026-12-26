"""Single-token and explicit-list calls on unlabeled tasks. Logs stay local."""

import argparse
import json
import os
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

os.environ["HF_HUB_OFFLINE"] = "1"
import mlx.core as mx
import numpy as np
from mlx_lm import load, stream_generate

from views import ROOT, build, digest, order, parse, sequence, serialize, token_ids, top


def single(steps):
    """Collect the first vector even for an immediate stop."""
    pieces = []
    first = None
    for step in steps:
        if first is None:
            first = step
        pieces.append(step.text)
    return first, step, "".join(pieces)


def diagnostic(scores, first):
    # The entire vocabulary matters only for the top-20 access sensitivity.
    vector = np.asarray(scores.astype(mx.float32))
    assert vector.ndim == 1 and vector[first] == vector.max()
    threshold = np.partition(vector, -20)[-20]
    high = np.flatnonzero(vector > threshold).tolist()
    tied = np.flatnonzero(vector == threshold)[: 20 - len(high)].tolist()
    return sorted(high + tied, key=lambda i: (-float(vector[i]), i))


def call(model, tok, lookup, task, mode):
    scores = mode.endswith("scores")
    cap = 1 if scores else 32
    start = perf_counter_ns()
    f = build(task, mode)
    text = serialize(tok, f)
    ids = [lookup[s] for s in f.labels] if scores else None
    first, final, reply = single(stream_generate(model, tok, text, max_tokens=cap))
    done = perf_counter_ns()
    if scores:
        values = first.logprobs[mx.array(ids)].astype(mx.float32).tolist()
        choice = top(values, ids)
        strict = None
    else:
        choice, strict = parse(reply, f.labels)
    numbers = [f.numbers[i] for i in choice]
    picked = perf_counter_ns()
    if not scores:
        ids = [lookup[s] for s in f.labels]
        values = first.logprobs[mx.array(ids)].astype(mx.float32).tolist()
    return {
        "key": task["key"],
        "mode": mode,
        "input": int(final.prompt_tokens),
        "output": int(final.generation_tokens),
        "stop": final.finish_reason,
        "prompt_sha": digest(text),
        "answer_sha": digest(reply),
        "answer": reply,
        "strict": strict,
        "first": int(first.token),
        "lexicon": diagnostic(first.logprobs, first.token),
        "values": values,
        "picked": numbers,
        "generation_ms": round((done - start) / 1e6, 4),
        "ms": round((picked - start) / 1e6, 4),
    }


def run(args):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for entry in (ROOT / "frozen.sha256").read_text().splitlines():
        expected, name = entry.split()
        assert sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    preflight = json.loads((ROOT / "preflight.json").read_text())
    tasks = sequence([args.tasks, args.extra])
    cases = preflight["cases"]
    assert [t["key"] for t in tasks] == [m["key"] for m in cases]
    model, tok = load(str(args.model.resolve()))
    lookup = token_ids(tok)
    assert lookup == preflight["tokens"]
    demo = {
        "path": "demo.py",
        "key": "demo",
        "question": "Correct the subtraction.",
        "source": "a = 1\nb = 2\nc = 3\nn = a + b\nm = n + c\nprint(m)\n",
    }
    for mode in ("full-list", "short-scores"):
        c = call(model, tok, lookup, demo, mode)
        assert len(c["values"]) == 6
        print("warmup", mode, c["input"], c["output"], c["picked"], flush=True)
    if args.log.exists() and not args.resume:
        raise FileExistsError(args.log)
    saved = (
        [json.loads(s) for s in args.log.read_bytes().splitlines()]
        if args.log.exists()
        else []
    )
    assert len(saved) <= 804
    with args.log.open("a") as out:
        count = 0
        for t, m in zip(tasks, cases, strict=True):
            for mode in order(t["key"]):
                r = (
                    saved[count]
                    if count < len(saved)
                    else call(model, tok, lookup, t, mode)
                )
                assert (t["key"], mode) == (r["key"], r["mode"])
                assert all(r[k] == value for k, value in m["arms"][mode].items())
                assert digest(r["answer"]) == r["answer_sha"]
                if count >= len(saved):
                    print(
                        json.dumps(r, separators=(",", ":"), allow_nan=False),
                        file=out,
                        flush=True,
                    )
                count += 1
                if count % 20 == 0 or count == 804:
                    print(count, "of 804 rankings", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("model", "tasks", "extra", "log"):
        p.add_argument(arg, type=Path)
    p.add_argument("--resume", action="store_true")
    run(p.parse_args())
