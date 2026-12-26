"""Recreate each archived question, model input count and visible answer length."""

import argparse
import json
from collections import Counter
from pathlib import Path

from codec import compact
from live import HERE, digest, question, views
from mlx_lm.utils import load_tokenizer


def check(model, renders, log):
    tokenizer = load_tokenizer(model.resolve())
    records = [json.loads(r) for r in log.read_text().splitlines()]
    assert len(records) == 288
    counts = Counter()
    for (key, mode, view, names), r in zip(views(renders), records, strict=True):
        if mode == "compact":
            assert view == compact(
                (renders / "after" / key).read_text(), path="/workspace/module.py"
            )
        assert key == r["key"] and mode == r["mode"] and digest(view) == r["view_hash"]
        prompt = tokenizer.apply_chat_template(
            question(view, names), tokenize=False, add_generation_prompt=True
        )
        assert digest(prompt) == r["prompt_sha"]
        special = tokenizer.bos_token is None or not prompt.startswith(
            tokenizer.bos_token
        )
        assert len(tokenizer.encode(prompt, add_special_tokens=special)) == r["input"]
        counts["prompts"] += 1
        counts["input_tokens"] += r["input"]
        counts["output_tokens"] += r["output"]
        # Decoding is not injective. Output tokens include the final stop
        # token. Re-encoding the text is a cross-check, not a new generation.
        assert r["stop"] in ("length", "stop")
        canonical = len(tokenizer.encode(r["answer"], add_special_tokens=False)) + (
            r["stop"] == "stop"
        )
        counts["output_length_disagreements"] += canonical != r["output"]
    print(dict(counts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("renders", type=Path)
    parser.add_argument("log", type=Path, nargs="?", default=HERE / "live.jsonl")
    args = parser.parse_args()
    check(args.model, args.renders, args.log)
