# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1"]
# ///
"""Emit stream.py's full digest order with eight smaller sorts."""

import argparse
import json
import sys
from pathlib import Path

import duckdb

from stream import incremental, qwen


def write(root, split):
    tools = qwen.instructions(root)
    source = str(root / (split + ".parquet"))
    query = """select repo, instance_id, trajectory from read_parquet(?)
               where left(sha256(repo), 1) in (?, ?)
               order by sha256(repo), sha256(instance_id)"""
    seen, repos = set(), {}
    digits = "0123456789abcdef"
    for x, y in zip(digits[::2], digits[1::2], strict=True):
        with duckdb.connect(config={"threads": 1, "memory_limit": "2GB"}) as db:
            cursor = db.execute(query, [source, x, y])
            while batch := cursor.fetchmany(12):
                for repo, issue, messages in batch:
                    assert issue not in seen
                    seen.add(issue)
                    ix = repos.setdefault(repo, len(repos))
                    turns = list(incremental(messages, tools))
                    assert turns
                    data = json.dumps(
                        [ix, turns], ensure_ascii=False, separators=(",", ":")
                    )
                    sys.stdout.buffer.write(data.encode("utf-8") + b"\n")
    assert (len(seen), len(repos)) == {"dev": (1605, 350), "test": (4701, 1473)}[split]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("split", choices=("dev", "test"))
    a = p.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    write(a.root, a.split)
