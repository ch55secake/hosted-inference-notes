"""Score an earlier answer against a new chat, with a terminal token.

This file generates no calls outside the local model. No program execution.
"""

import sys
from hashlib import sha256
from math import isfinite
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-draft"))

from block import cache_prefix, stock

LIMIT = 512
END = "<|im_end|>"


def digest(text):
    return sha256(text.encode()).hexdigest()


def prompt_ids(tok, messages):
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    ids = tok.encode(text, add_special_tokens=False)
    return digest(text), ids


def proposal(tok, text, cap=LIMIT):
    """Use a canonical spelling even when the earlier token stream is absent."""
    ids = tok.encode(text, add_special_tokens=False)
    end = tok.encode(END, add_special_tokens=False)
    stops = set(tok.eos_token_ids)
    if len(end) != 1 or end[0] not in stops:
        raise ValueError("No known terminal token")
    if not ids or len(ids) >= cap or stops.intersection(ids) or tok.decode(ids) != text:
        return []
    return ids + end


def summarize(ids, predicted, gap):
    if not isfinite(gap) or gap < 0 or not ids or len(ids) != len(predicted):
        raise ValueError("Invalid verification record")
    p = next(
        (
            i
            for i, pair in enumerate(zip(ids, predicted, strict=True))
            if pair[0] != pair[1]
        ),
        len(ids),
    )
    return {"draft": len(ids), "prefix": p, "match": p == len(ids), "gap": gap}


def verify(model, cache, last, candidate):
    """One block. The unused positions of a mismatched draft supply no credit."""
    import mlx.core as mx
    from mlx_lm.models.cache import trim_prompt_cache

    before = [c.offset for c in cache]
    length = len(candidate)
    if length < 2:
        raise ValueError("Require a nonempty reply and an end token")
    x = mx.array([[last, *candidate[:-1]]])
    logits = model(x, cache=cache)[0]
    assert logits.shape[0] == length
    # Same normalization as the library's greedy generation step.
    scores = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
    winner = mx.argmax(scores, axis=-1)
    pair = mx.topk(scores, k=2, axis=-1).astype(mx.float32)
    low = mx.min(mx.abs(pair[:, 0] - pair[:, 1]))
    mx.eval(winner, low)
    result = summarize(candidate, winner.tolist(), float(low.item()))
    # Restore the prompt even for accepted replies. All fallback calls use it.
    if trim_prompt_cache(cache, length) != length or before != [
        c.offset for c in cache
    ]:
        raise RuntimeError("Failed to restore the prompt")
    return result


def baseline(model, cache, tok, last, cap=LIMIT):
    return stock(model, cache, last, set(tok.eos_token_ids), cap)


def prefill(model, ids):
    return cache_prefix(model, ids)


def accepts(meta, threshold):
    if not isfinite(threshold) or threshold < 0:
        raise ValueError("Invalid margin")
    return bool(meta and meta["match"] and meta["gap"] >= threshold)
