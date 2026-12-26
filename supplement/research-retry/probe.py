"""Check canonical failed replies against already measured retry outcomes.

Engineering calibration on paper 15. Does not access the new cohort.
"""

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter_ns

from history import rows, selected
from repeat import HERE, digest, prefill, prompt_ids, proposal, verify

sys.path.insert(0, str(HERE.parent / "research-address"))

from checkpoint import signature, verify_snapshot


def packets(root):
    for part in ("test", "he"):
        data = selected(part)
        feedback = rows(root / part / "feedback.jsonl")
        for msg, old in zip(feedback, data, strict=True):
            assert msg["id"] == old["id"]
            before = msg["messages"][-2]
            assert before["role"] == "assistant"
            assert digest(before["content"]) == old["calls"]["rewrite"]["answer_sha"]
            yield part, msg, old


def run(model, tok, part, msg, old):
    import mlx.core as mx

    messages = msg["messages"]
    n = old["calls"]["retry"]
    mx.synchronize()
    start = perf_counter_ns()
    key, ids = prompt_ids(tok, messages)
    assert n["prompt_sha"] == key and n["input"] == len(ids)
    cache = prefill(model, ids)
    mx.synchronize()
    ready = perf_counter_ns()
    draft = proposal(tok, messages[-2]["content"])
    meta = verify(model, cache, ids[-1], draft) if draft else None
    mx.synchronize()
    end = perf_counter_ns()
    return {
        "part": part,
        "id": old["id"],
        "prompt_sha": key,
        "input": len(ids),
        "before_sha": old["calls"]["rewrite"]["answer_sha"],
        "snapshot": signature("7"),
        "prefill_ns": ready - start,
        "block_ns": end - ready,
        "verification": meta,
    }


def main(args):
    from mlx_lm import load

    assert __debug__
    verify_snapshot(args.root / "model", "7")
    data = list(packets(args.root))
    assert len(data) == 201
    if args.out.exists() and not args.resume:
        raise FileExistsError(args.out)
    prior = rows(args.out) if args.out.exists() else []
    assert len(prior) <= len(data)
    model, tok = load(str((args.root / "model").resolve()))
    with args.out.open("a") as dest:
        for i, (split, msg, old) in enumerate(data):
            if i < len(prior):
                rec = prior[i]
                assert rec["id"] == msg["id"] and rec["part"] == split
                assert rec["prompt_sha"] == old["calls"]["retry"]["prompt_sha"]
                assert rec["snapshot"] == signature("7")
                continue
            info = run(model, tok, split, msg, old)
            print(
                json.dumps(info, separators=(",", ":"), allow_nan=False),
                file=dest,
                flush=True,
            )
            if (i + 1) % 12 == 0 or i + 1 == len(data):
                print(i + 1, "of", len(data), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--resume", action="store_true")
    main(p.parse_args())
