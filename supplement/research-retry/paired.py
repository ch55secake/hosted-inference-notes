"""Measure complete repeat checks in blocked, randomized retry requests.

The model only produces data. A distinct process handles all visible tests.
"""

import argparse
from math import isfinite
from pathlib import Path
from time import perf_counter_ns

from cohort import ARMS, SIZES, dialog, frozen, order, packets

# The cohort module configures imports of adjacent paper implementations.
# isort: split
from checkpoint import signature, verify_snapshot
from edits import unfence
from online import encode, file_digest, record, rows

from repeat import (
    LIMIT,
    accepts,
    baseline,
    digest,
    prefill,
    prompt_ids,
    proposal,
    verify,
)

BUDGET = 192


def fingerprint(tokens):
    return digest(",".join(map(str, tokens)))


class Capture:
    """Retain the block's output through the end of this one trial."""

    def __init__(self, model):
        self.model = model
        self.logits = None

    def __call__(self, x, *, cache):
        if self.logits is not None:
            raise RuntimeError("Only one verification pass is allowed")
        self.logits = self.model(x, cache=cache)
        return self.logits


def runners(logits, tokens):
    """Second-best token IDs and log probability losses. Only for a matched draft."""
    import mlx.core as mx

    values = logits[0]
    scores = values - mx.logsumexp(values, axis=-1, keepdims=True)
    ids = mx.array(tokens)[:, None]
    winners = mx.take_along_axis(scores, ids, axis=-1)
    masked = mx.where(
        mx.arange(scores.shape[-1])[None, :] == ids, -float("inf"), scores
    )
    runners = mx.argmax(masked, axis=-1, keepdims=True)
    runner_scores = mx.take_along_axis(scores, runners, axis=-1)
    gaps = (winners.astype(mx.float32) - runner_scores.astype(mx.float32)).reshape(-1)
    mx.eval(runners, gaps)
    ans = list(zip(gaps.tolist(), runners.reshape(-1).tolist(), strict=True))
    assert len(ans) == len(tokens)
    assert all(
        isfinite(g) and g >= 0 and v != i for (g, v), i in zip(ans, tokens, strict=True)
    )
    return ans


def edits(tok, ids, choices):
    """Rank single substitutions by the conditional loss at the edited position."""
    assert len(ids) == len(choices) and ids[-1] in tok.eos_token_ids
    previous = unfence(tok.decode(ids[:-1]))
    seen = {previous}
    forbidden = set(tok.all_special_ids) | set(tok.eos_token_ids)
    vocab = len(tok)
    out = []
    ranked = sorted(range(len(ids) - 1), key=lambda i: (choices[i][0], i))
    for j in ranked:
        gap, word = choices[j]
        if word in forbidden or word >= vocab or word < 0 or word == ids[j]:
            continue
        changed = ids[:j] + [word] + ids[j + 1 : -1]
        text = unfence(tok.decode(changed))
        if (
            not text.strip()
            or text in seen
            or "\ufffd" in text
            or "\0" in text
            or "<|" in text
            or "|>" in text
        ):
            continue
        seen.add(text)
        out.append({"position": j, "gap": gap, "sha": digest(text), "text": text})
        if len(out) == BUDGET:
            break
    return out


def measure(model, tok, messages, arm, margin):
    import mlx.core as mx

    stop = set(tok.eos_token_ids)
    mx.synchronize()
    start = perf_counter_ns()
    prompt_hash, prompt = prompt_ids(tok, dialog(messages, arm))
    cache = prefill(model, prompt)
    mx.synchronize()
    ready = perf_counter_ns()
    rejected = messages[-2]["content"]
    block = None
    verified = False
    inspect = None
    tested = None
    if arm == "verify":
        draft = proposal(tok, rejected)
        if draft:
            inspect = Capture(model)
            block = verify(inspect, cache, prompt[-1], draft)
            block["candidate_sha"] = fingerprint(draft)
            verified = accepts(block, margin)
        if not verified:
            inspect = None
        mx.synchronize()
        tested = perf_counter_ns()
    ids = draft if verified else baseline(model, cache, tok, prompt[-1])
    mx.synchronize()
    stopped = ids[-1] in stop
    reply = tok.decode(ids[:-1] if stopped else ids)
    end = perf_counter_ns()
    assert 0 < len(ids) <= LIMIT and (stopped or len(ids) == LIMIT)
    assert not stop.intersection(ids[:-1])
    extra = 0
    variants = []
    if verified:
        assert reply == rejected
        t = perf_counter_ns()
        scores = runners(inspect.logits, draft)
        assert min(x for x, _ in scores) == block["gap"]
        variants = edits(tok, draft, scores)
        mx.synchronize()
        extra = perf_counter_ns() - t
    return {
        "arm": arm,
        "input": len(prompt),
        "output": len(ids),
        "stopped": stopped,
        "prompt_sha": prompt_hash,
        "token_sha": fingerprint(ids),
        "answer_sha": digest(reply),
        "block": block,
        "accepted": verified,
        "pre_ns": ready - start,
        "decode_ns": end - ready,
        "verify_ns": tested - ready if tested is not None else 0,
        "total_ns": end - start,
        "edit_ns": extra,
        "variants": variants,
        "text": reply,
        "ids": ids,
    }


def validate_trial(r, feedback, arm, size, threshold, tok=None):
    assert r["id"] == feedback["id"] and r["arm"] == arm
    assert (
        r["snapshot"] == signature(size)
        and r["messages_sha"] == feedback["messages_sha"]
    )
    assert r["threshold"] == threshold and r["input"] > 0
    if tok is not None:
        h, n = prompt_ids(tok, dialog(feedback["messages"], arm))
        assert (h, len(n)) == (r["prompt_sha"], r["input"])
        assert fingerprint(r["ids"]) == r["token_sha"] and len(r["ids"]) == r["output"]
        assert digest(r["text"]) == r["answer_sha"]
        assert bool(tok.eos_token_ids.intersection(r["ids"])) == r["stopped"]
        assert tok.decode(r["ids"][:-1] if r["stopped"] else r["ids"]) == r["text"]
        if arm == "verify":
            draft = proposal(tok, feedback["messages"][-2]["content"])
            assert bool(draft) == bool(r["block"])
            if draft:
                assert r["block"]["candidate_sha"] == fingerprint(draft)
    assert 0 < r["output"] <= LIMIT and (r["stopped"] or r["output"] == LIMIT)
    assert r["total_ns"] == r["pre_ns"] + r["decode_ns"]
    assert r["pre_ns"] > 0 and 0 <= r["verify_ns"] < r["decode_ns"]
    assert (arm == "verify") == (r["verify_ns"] > 0)
    b = r["block"]
    if b is not None:
        assert arm == "verify" and 2 <= b["draft"] <= LIMIT
        assert 0 <= b["prefix"] <= b["draft"] and b["match"] == (
            b["prefix"] == b["draft"]
        )
        assert isfinite(b["gap"]) and b["gap"] >= 0
    expected = bool(b and b["prefix"] == b["draft"] and b["gap"] >= threshold)
    assert expected is r["accepted"]
    variants = r["variants"]
    if expected:
        assert r["stopped"] and r["output"] == b["draft"]
        assert (
            r["token_sha"] == b["candidate_sha"]
            and r["answer_sha"] == feedback["before_sha"]
        )
        assert r["edit_ns"] > 0
        assert len(variants) == len({v["sha"] for v in variants}) <= BUDGET
        assert len(variants) == len({v["position"] for v in variants})
        ranks = [(v["gap"], v["position"]) for v in variants]
        assert ranks == sorted(ranks)
        for v in variants:
            assert (
                0 <= v["position"] < b["draft"] - 1
                and isfinite(v["gap"])
                and v["gap"] >= b["gap"]
            )
            if "text" in v:
                assert digest(v["text"]) == v["sha"]
    else:
        assert r["edit_ns"] == 0 and not variants


def trials(cohort, size):
    for item in cohort:
        for arm in order(item["id"], size):
            yield item, arm


def marker(i, item, arm, size, threshold):
    return {
        "sequence": i,
        "id": item["id"],
        "arm": arm,
        "size": size,
        "snapshot": signature(size),
        "threshold": threshold,
        "messages_sha": item["messages_sha"],
    }


def check_attempts(path, data, previous, size, threshold, *, repeat_unfinished=False):
    """Do not silently reissue an interrupted request on resume."""
    markers = rows(path) if path.exists() else []
    counts = {}
    last = -1
    for e in markers:
        j = e["sequence"]
        if j < 0 or j >= len(data) or j > len(previous) or j not in (last, last + 1):
            raise ValueError("Unexpected attempt order")
        item, arm = data[j]
        if e != marker(j, item, arm, size, threshold):
            raise ValueError("Mismatched trial marker")
        last = j
        counts[j] = counts.get(j, 0) + 1
    for j, row in enumerate(previous):
        if j not in counts or row["attempts"] != counts[j]:
            raise ValueError("Incomplete launch journal")
    if len(previous) in counts and not repeat_unfinished:
        raise ValueError("A trial was launched but no result was recorded")
    return counts


def benchmark(a):
    from mlx_lm import load

    if not __debug__:
        raise ValueError("Enable assertions")
    threshold = frozen()
    before = verify_snapshot(a.model, a.size)
    data = list(trials(packets(a.work, a.size), a.size))
    raw = a.work / f"trials-{a.size}.jsonl"
    if raw.exists() and not a.resume:
        raise FileExistsError(raw)
    previous = rows(raw) if raw.exists() else []
    assert len(previous) <= len(data)
    launches = a.work / f"launches-{a.size}.jsonl"
    counts = check_attempts(
        launches,
        data,
        previous,
        a.size,
        threshold,
        repeat_unfinished=a.resume and a.repeat_unfinished,
    )
    print("Confirmed", a.size, before, len(data), "trials", flush=True)
    model, tok = load(str(a.model.resolve()))
    warm = [
        {"role": "system", "content": "Return only Python."},
        {"role": "user", "content": "Print the sum of 2 and 3."},
        {"role": "assistant", "content": "print(2 - 3)"},
        {"role": "user", "content": "That result was incorrect. Try again."},
    ]
    for arm in ARMS[a.size]:
        demo = measure(model, tok, warm, arm, threshold)
        print("Warm-up", arm, demo["output"], demo["accepted"], flush=True)
    with raw.open("a") as dest:
        for i, (item, arm) in enumerate(data):
            if i < len(previous):
                validate_trial(previous[i], item, arm, a.size, threshold, tok)
                continue
            record(launches, marker(i, item, arm, a.size, threshold))
            trial = measure(model, tok, item["messages"], arm, threshold)
            trial.update(
                attempts=counts.get(i, 0) + 1,
                id=item["id"],
                messages_sha=item["messages_sha"],
                snapshot=before,
                threshold=threshold,
            )
            validate_trial(trial, item, arm, a.size, threshold, tok)
            print(encode(trial), file=dest, flush=True)
            if (i + 1) % 12 == 0 or i + 1 == len(data):
                print(i + 1, "of", len(data), flush=True)
    print("Closed", a.size, file_digest(raw), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("size", choices=SIZES)
    p.add_argument("model", type=Path)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--repeat-unfinished", action="store_true")
    benchmark(p.parse_args())
