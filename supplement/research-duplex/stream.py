# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1"]
# ///
"""Produce an inert bytestream from one pinned trace split, one issue at a time."""

import argparse
import json
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-toolrounds"))
import qwen


def incremental(messages, tools):
    """Each response ends at the stop token. Charge the next separating LF once."""
    start = 0
    for i, message in enumerate(messages):
        if message["role"] != "assistant":
            continue
        prelude = "".join(qwen.inputs(messages[start:i], tools))
        prompt = ("\n" if start else "") + prelude + qwen.HEADER
        yield prompt, qwen.assistant(message)
        start = i + 1


def write(root, split, limit=None):
    tools = qwen.instructions(root)
    source = str(root / (split + ".parquet"))
    query = """select repo, instance_id, trajectory from read_parquet(?)
               order by sha256(repo), sha256(instance_id)"""
    if limit is not None:
        assert split == "dev" and 0 < limit <= 1605
        query += " limit " + str(limit)
    seen = set()
    repos = {}
    with duckdb.connect(config={"threads": 1, "memory_limit": "2GB"}) as db:
        result = db.execute(query, [source])
        while batch := result.fetchmany(12):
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
    if limit is None:
        assert (len(seen), len(repos)) == {"dev": (1605, 350), "test": (4701, 1473)}[
            split
        ]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("split", choices=("dev", "test"))
    p.add_argument("--limit", type=int)
    a = p.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    write(a.root, a.split, a.limit)
