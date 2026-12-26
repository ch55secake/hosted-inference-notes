# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1"]
# ///
"""Stream one inert archive split, producing only ordinal and numeric records."""

import argparse
import json
import os
import sys
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from decoder import (
    EDITOR,
    END,
    MAIN,
    METHODS,
    OLD,
    STOP_ID,
    check_vocab,
    corpus,
    observation,
    propose,
)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-toolrounds"))
VOCAB_HASH = "19564a48c4f71a2a1b937cce34c737a1e662b171c5f5d7edf641a15cd896f07d"
ORDER = ["path", "new_str", "old_str", "command"]
SIZES = {"dev": (1605, 350), "test": (4701, 1473)}


def common(a, b):
    return next(
        (i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))
    )


def digest(text):
    return sha256(text.encode()).digest()


def replacements(message):
    entries = []
    for item in message.get("tool_calls") or ():
        f = item["function"]
        if f["name"] == EDITOR:
            args = json.loads(f["arguments"])
            if isinstance(args, dict) and args.get("command") == "str_replace":
                entries.append(args)
    return entries


def receipt(messages, i, path):
    """Diagnostic only, evaluated strictly after making the proposals."""
    calls = messages[i].get("tool_calls") or ()
    if i + 1 >= len(messages) or len(calls) != 1:
        return False
    reply = messages[i + 1]
    return bool(
        reply["role"] == "tool"
        and reply["name"] == EDITOR
        and calls[0].get("id")
        and reply.get("tool_call_id") == calls[0]["id"]
        and (reply["content"] or "").startswith(f"The file {path} has been edited. ")
    )


def score_event(i, ids, hit, encoder, memory, messages, entries):
    # All predictions have already been finalized, including abstentions.
    j, path, new, items = hit
    suffix = ids[j:]
    prefix = encoder.decode(ids[:j], skip_special_tokens=False)
    text = encoder.decode(suffix, skip_special_tokens=False)
    encoded = encoder.encode(text)
    assert encoder.encode(prefix).ids == ids[:j]
    assert encoded.ids == suffix
    assert suffix and suffix[-1] == STOP_ID
    blocks = corpus(memory.get(path, ()), MAIN)
    canonical = text.startswith(OLD) and text.endswith(END)
    old = text[len(OLD) : -len(END)] if canonical else None
    present = canonical and any("\n" + old + "\n" in "\n" + t + "\n" for t in blocks)
    same = canonical and new.count("\n") == old.count("\n")
    body = 0
    if canonical:
        assert OLD + old + END == text
        # Byte-level BPE uses one alphabet character per byte. The literal
        # special-token spellings in this vocabulary are ASCII as well.
        pos = 0
        stop = len(OLD) + len(old.encode("utf-8"))
        for piece in encoder.decode_tokens(suffix, skip_special_tokens=False):
            end = pos + len(piece)
            body += int(len(OLD) <= pos < end <= stop)
            pos = end
        assert pos == len(text.encode("utf-8"))
    direct = (
        len(entries) == 1
        and list(entries[0]) == ORDER
        and entries[0]["path"] == path
        and entries[0]["new_str"] == new
        and entries[0]["old_str"] == old
    )
    success = receipt(messages, i, path)
    syntax = encoder.encode(OLD).ids
    stats = [[len(items[method]), common(suffix, items[method])] for method in METHODS]
    assert items["primary"] != suffix or (canonical and present)
    return [
        i,
        len(ids),
        j,
        int(canonical),
        int(success),
        int(old == new),
        int(bool(blocks)),
        int(present),
        int(same),
        body,
        int(direct),
        len(syntax),
        common(suffix, syntax),
        *stats,
    ]


def measure(messages, encoder, render):
    memory = defaultdict(list)
    turns = output = replaces = ordered = internal_stops = 0
    probes = []
    for i, msg in enumerate(messages):
        if i and msg["role"] == "tool":
            source = observation(messages[i - 1], msg)
            if source is not None:
                memory[source.path].append(source)
        if msg["role"] != "assistant":
            continue
        ids = encoder.encode(render(msg)).ids
        hit = propose(iter(ids), memory, encoder)
        turns += 1
        output += len(ids)
        internal_stops += int(STOP_ID in ids[:-1])
        entries = replacements(msg)
        replaces += len(entries)
        ordered += sum(list(entry) == ORDER for entry in entries)
        if hit is not None:
            probes.append(score_event(i, ids, hit, encoder, memory, messages, entries))
    return [turns, output, replaces, ordered, internal_stops, probes]


def number(rows):
    """Replace digests with consecutive integer ordinals. No text in the ledger."""
    repos = {}
    for i, (repo, _, stats) in enumerate(sorted(rows)):
        yield [repos.setdefault(repo, len(repos)), i, *stats]


def ledger(root, split):
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["RAYON_NUM_THREADS"] = "1"
    import duckdb
    from qwen import assistant
    from tokenizers import Tokenizer

    vocab = root / "tokenizer.json"
    assert sha256(vocab.read_bytes()).hexdigest() == VOCAB_HASH
    encoder = Tokenizer.from_file(str(vocab)).compile()
    check_vocab(encoder)
    source = root / (split + ".parquet")
    rows = []
    with duckdb.connect(config={"threads": 1, "memory_limit": "1GB"}) as db:
        stream = db.execute(
            "select repo, instance_id, trajectory from read_parquet(?)", [str(source)]
        )
        while batch := stream.fetchmany(12):
            for repo, issue, messages in batch:
                rows.append(
                    (digest(repo), digest(issue), measure(messages, encoder, assistant))
                )
                if len(rows) % 500 == 0:
                    print(split, len(rows), flush=True)
    assert len(rows) == len({r[1] for r in rows}) == SIZES[split][0]
    assert len({r[0] for r in rows}) == SIZES[split][1]
    return list(number(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("split", choices=SIZES)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    data = ledger(args.root, args.split)
    with args.out.open("x") as out:
        for row in data:
            print(json.dumps(row, separators=(",", ":")), file=out)
    print("Scored", len(data), "issues", flush=True)
