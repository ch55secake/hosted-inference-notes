"""Check a terminal draft or a static prefix with a causal MLX model.

A returned token is only text. This module never invokes a tool. Each
request owns its cache and the caller discards it after generation.
"""

from math import isfinite


def permitted(expected, proposed, min_gap, threshold):
    if not isfinite(threshold) or threshold <= 0:
        raise ValueError("A positive finite margin is required")
    return (
        len(expected) > 0
        and expected == proposed
        and isfinite(min_gap)
        and min_gap >= threshold
    )


def check_shape(ids, stops, cap, final):
    if not ids or len(ids) > cap:
        raise ValueError("Wrong draft length")
    if set(ids[:-1]) & stops or (ids[-1] in stops) != final:
        raise ValueError("Incorrect stop position")


def cache_prefix(model, tokens):
    import mlx.core as mx
    from mlx_lm.models.cache import can_trim_prompt_cache, make_prompt_cache

    if len(tokens) < 2:
        raise ValueError("Need a nonempty prefix")
    cache = make_prompt_cache(model)
    if not cache or not can_trim_prompt_cache(cache):
        raise ValueError("This verifier needs a trimmable cache")
    prefix = mx.array(tokens[:-1])
    for start in range(0, prefix.size, 2048):
        model(prefix[None, start : start + 2048], cache=cache)
        mx.eval([c.state for c in cache])
    assert all(c.offset == len(tokens) - 1 for c in cache)
    return cache


def stock(model, cache, last, stops, cap):
    import mlx.core as mx
    from mlx_lm.generate import generate_step, generation_stream

    out = []
    # Keep the library generator's normal pipelining and greedy sampler.
    steps = generate_step(mx.array([last]), model, max_tokens=cap, prompt_cache=cache)
    try:
        for token, _ in steps:
            out.append(int(token))
            if token in stops:
                break
    finally:
        steps.close()
        # Include the library’s in-flight lookahead in this trial.
        mx.synchronize(generation_stream)
    return out


def serial(model, cache, last, stops, cap):
    import mlx.core as mx

    out = []
    word = mx.array([[last]])
    for _ in range(cap):
        logit = model(word, cache=cache)[:, -1, :]
        word = mx.argmax(logit, axis=-1, keepdims=True)
        y = int(word.item())
        out.append(y)
        if y in stops:
            break
    return out


def verify(model, cache, last, draft, threshold):
    """Return only after checking every causal prediction, including the stop."""
    import mlx.core as mx
    from mlx_lm.models.cache import trim_prompt_cache

    before = [c.offset for c in cache]
    d = len(draft)
    block = mx.array([[last] + draft[:-1]])
    values = model(block, cache=cache)[0]
    if values.shape[0] != d:
        raise ValueError("All positions are required")
    # Only reductions over the vocabulary leave the accelerator.
    top = mx.argmax(values, axis=-1)
    two = mx.topk(values, k=2, axis=-1).astype(mx.float32)
    gap = mx.min(mx.abs(two[:, 0] - two[:, 1]))
    mx.eval(top, gap)
    greedy = top.tolist()
    margin = float(gap.item())
    ok = permitted(draft, greedy, margin, threshold)
    if not ok:
        if trim_prompt_cache(cache, d) != d or before != [c.offset for c in cache]:
            raise RuntimeError("Cannot restore the input cache")
    length = next(
        (i for i, (a, b) in enumerate(zip(greedy, draft, strict=True)) if a != b), d
    )
    return dict(accepted=ok, match=greedy == draft, length=d, prefix=length, gap=margin)


def assisted(model, cache, last, stops, cap, draft, threshold, *, terminal):
    check_shape(draft, stops, cap, terminal)
    info = verify(model, cache, last, draft, threshold)
    if not info["accepted"]:
        # Re-run the entire ordinary decode, including the very first token.
        return serial(model, cache, last, stops, cap), info
    if terminal:
        return draft, info
    tail = serial(model, cache, draft[-1], stops, cap - len(draft))
    return draft + tail, info
