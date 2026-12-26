# /// script
# requires-python = ">=3.12"
# dependencies = ["tokenizers==1.0.1"]
# ///
"""Reproduce the invented example in the paper, with no archive records."""

import argparse
import json
from pathlib import Path

import codec
import cohort

import qwen  # isort: skip


def example(root):
    file = "def cap(n):\n    limit = 100\n    return min(n, limit)\n"
    snap = codec.Snapshot("cap.py", file.encode())
    old = file[file.index("    ") : -1]
    new = old.replace("100", "120")
    args = {"path": "cap.py", "command": "str_replace", "old_str": old, "new_str": new}
    packets, short, _ = codec.prepare(snap, None, args)
    assert snap.interval(old) == (12, 52)
    assert codec.splice(old, new) == [13, 26, "2"]
    assert short["old_str"] == "00" and short["new_str"] == "20"
    assert codec.unpack(packets["span_splice"], snap) == (None, args)
    func = {"name": cohort.EDITOR, "arguments": json.dumps(args)}
    msg = {"content": None, "tool_calls": [{"function": func}]}
    native = qwen.HEADER + qwen.assistant(msg) + "\n"
    tokenizer = qwen.Counter(root)
    costs = {k: tokenizer.count(record) for k, record in packets.items()}
    costs["native"] = tokenizer.count(native)
    assert [costs[k] for k in ("native", "span_splice", "splice")] == [85, 71, 50]
    print(packets["span_splice"])
    for name in (
        "native",
        "span",
        "span_splice",
        "literal",
        "splice",
        "runs",
        "deflate",
    ):
        print(name, costs[name])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    example(parser.parse_args().data)
