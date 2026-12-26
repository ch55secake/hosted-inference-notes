"""Verify exact questions, input lengths and label-token changes before inference."""

import argparse
import json
from pathlib import Path

from mlx_lm.utils import load_tokenizer

from handles import HERE, digest, render
from interact import order, serialize


def measure(model, tasks):
    tokenizer = load_tokenizer(model.resolve())
    records = [json.loads(r) for r in tasks.read_text().splitlines()]
    members = json.loads((HERE / "membership.json").read_text())["files"]
    results = []
    for t, case in zip(records, members, strict=True):
        assert t["key"] == case["key"] and t["path"] == case["path"]
        assert digest(t["question"]) == case["question_hash"]
        assert digest(t["source"]) == case["source_hash"]
        net = set()
        for mode in order(t["key"]):
            view = render(t["path"], t["source"], mode)
            text = serialize(tokenizer, t, mode)
            special = tokenizer.bos_token is None or not text.startswith(
                tokenizer.bos_token
            )
            size = len(tokenizer.encode(text, add_special_tokens=special))
            count = sum(
                len(tokenizer.encode(s, add_special_tokens=False)) for s in view.names
            )
            if mode == "dictionary":
                assert count == len(view.names)
            net.add(size - count)
            results.append(
                {
                    "key": t["key"],
                    "mode": mode,
                    "size": size,
                    "tags": count,
                    "sha": digest(text),
                }
            )
        assert len(net) == 1, (t["key"], net)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("tasks", type=Path)
    a = p.parse_args()
    print(json.dumps(measure(a.model, a.tasks), separators=(",", ":")))
