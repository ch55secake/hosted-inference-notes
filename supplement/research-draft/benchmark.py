"""Time four next-action decoders with a private log. Never run a generated call."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter_ns

os.environ["HF_HUB_OFFLINE"] = "1"
from block import assisted, cache_prefix, serial, stock
from dialog import (
    CAP,
    HERE,
    NAMES,
    candidate,
    digest,
    sequence,
    serialize,
    tasks,
    token_digest,
)


def trial(model, tok, task, method, threshold):
    import mlx.core as mx

    stops = set(tok.eos_token_ids)
    mx.synchronize()
    start = perf_counter_ns()
    prompt, tokens = serialize(tok, task)
    cache = cache_prefix(model, tokens)
    mx.synchronize()
    ready = perf_counter_ns()
    meta, proposal = None, None
    if method in ("stock", "serial"):
        decode = stock if method == "stock" else serial
        ids = decode(model, cache, tokens[-1], stops, CAP)
    else:
        proposal = tok.encode(candidate(task["path"], method), add_special_tokens=False)
        ids, meta = assisted(
            model,
            cache,
            tokens[-1],
            stops,
            CAP,
            proposal,
            threshold,
            terminal=method == "complete",
        )
    mx.synchronize()
    text = tok.decode(ids)
    end = perf_counter_ns()
    assert 0 < len(ids) <= CAP
    assert not set(ids[:-1]) & stops
    assert len(ids) == CAP or ids[-1] in stops
    return dict(
        key=task["key"],
        method=method,
        threshold=threshold,
        input=len(tokens),
        prompt_sha=digest(prompt),
        proposal_sha=token_digest(proposal) if proposal else None,
        block=meta,
        output=len(ids),
        stopped=ids[-1] in stops,
        ids=ids,
        token_sha=token_digest(ids),
        text_sha=digest(text),
        prefill_ns=ready - start,
        decode_ns=end - ready,
        total_ns=end - start,
    )


def validate(rec, method, meta, threshold):
    assert rec["key"] == meta["key"] and rec["method"] == method
    assert rec["threshold"] == threshold
    assert rec["input"] == meta["input"] and rec["prompt_sha"] == meta["prompt_sha"]
    if method in ("complete", "syntax"):
        prefix = "draft" if method == "complete" else "syntax"
        assert rec["proposal_sha"] == meta[prefix + "_sha"]
        assert rec["block"]["length"] == meta[prefix]
    else:
        assert rec["block"] is None and rec["proposal_sha"] is None
    assert token_digest(rec["ids"]) == rec["token_sha"]
    assert rec["total_ns"] == rec["prefill_ns"] + rec["decode_ns"]


def run(a):
    import sys
    from mlx_lm import load

    sys.path.insert(0, str(HERE.parent / "research-address"))
    from checkpoint import verify_snapshot

    print("Verified model", verify_snapshot(a.model, a.size), flush=True)

    if not __debug__:
        raise RuntimeError("Enable assertions")
    if a.split == "test":
        from archive_score import verify

        verify("live.sha256")
    prompt_index = json.loads((HERE / "preflight.json").read_text())[a.size][a.split]
    metadata = {v["key"]: v for v in prompt_index}
    cases = list(sequence(tasks(a.packets, a.split)))
    if a.out.exists() and not a.resume:
        raise FileExistsError(a.out)
    prior = (
        list(map(json.loads, a.out.read_text().splitlines())) if a.out.exists() else []
    )
    assert len(prior) <= len(cases)
    if len(prior) == len(cases):
        for (task, method), result in zip(cases, prior, strict=True):
            validate(result, method, metadata[task["key"]], a.margin)
        print("Already complete", a.split, a.size, flush=True)
        return
    model, tok = load(str(a.model.resolve()))
    warmup = dict(
        key="warmup",
        path="/workspace/demo/check_sum.py",
        preamble="I will check the result with an example.",
        text="a = 1 + 2\nprint(a)",
    )
    for k in NAMES:
        r = trial(model, tok, warmup, k, a.margin)
        print(
            "Warm-up",
            k,
            r["output"],
            r["block"],
            round(r["total_ns"] / 1e6, 3),
            flush=True,
        )
    with a.out.open("a") as stream:
        for i, (task, method) in enumerate(cases):
            rec = (
                prior[i]
                if i < len(prior)
                else trial(model, tok, task, method, a.margin)
            )
            validate(rec, method, metadata[task["key"]], a.margin)
            if i < len(prior):
                continue
            print(
                json.dumps(rec, allow_nan=False, separators=(",", ":")),
                file=stream,
                flush=True,
            )
            if (i + 1) % 16 == 0 or i + 1 == len(cases):
                print(a.split, a.size, i + 1, "of", len(cases), flush=True)
    print("Journal", sha256(a.out.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("size", choices=("7", "4"))
    p.add_argument("split", choices=("dev", "test"))
    p.add_argument("packets", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--margin", type=float, default=1.0)
    p.add_argument("--resume", action="store_true")
    run(p.parse_args())
