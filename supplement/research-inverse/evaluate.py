# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1"]
# ///
"""Run the locked predictor with a post-prediction Unicode diagnostic correction."""

import argparse
import json
import os
from collections import Counter, defaultdict
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from unicodedata import normalize

from decoder import (
    END,
    MAIN,
    METHODS,
    OLD,
    STOP_ID,
    check_vocab,
    corpus,
    observation,
    predict,
    propose,
)
from measure import ORDER, SIZES, VOCAB_HASH, digest, number, replacements, score_event


def normalize_display(display, encoder):
    """Only the post-prediction occurrence test sees the normalized display."""
    text = normalize("NFC", display.text)
    if text == display.text:
        return display
    raw = encoder.encode(display.text).ids
    assert encoder.encode(text).ids == raw
    assert encoder.decode(raw, skip_special_tokens=False) == text
    return replace(display, text=text)


def audited_event(i, ids, hit, encoder, memory, messages, entries, rendered, log):
    # The trigger and ALL ten proposals are fixed before entering this function.
    j, path, new, items = hit
    history = memory.get(path, ())
    normalized = {path: tuple(normalize_display(h, encoder) for h in history)}
    row = score_event(i, ids, hit, encoder, normalized, messages, entries)
    target = ids[j:]
    decoded = encoder.decode(target, skip_special_tokens=False)
    old = decoded[len(OLD) : -len(END)] if row[3] else None
    raw_present = bool(
        row[3]
        and any("\n" + old + "\n" in "\n" + t + "\n" for t in corpus(history, MAIN))
    )
    log["triggers"] += 1
    log["raw_display_contains_decoded_target"] += int(raw_present)
    log["normalized_display_contains_decoded_target"] += row[7]
    log["presence_changed"] += int(raw_present != row[7])
    log["presence_lost"] += int(raw_present and not row[7])
    if items["primary"] == target and not raw_present:
        # Precisely the condition in the original post-hoc assertion.
        assert row[3] and row[7]
        log["would_fail_locked_diagnostic"] += 1
    else:
        original = score_event(i, ids, hit, encoder, memory, messages, entries)
        assert row[:7] + row[8:] == original[:7] + original[8:]
        assert original[7] == int(raw_present)
        log["checked_against_locked_record"] += 1

    # Independent raw-character equality check on all token-exact proposals.
    # To locate the suffix, also check the ID prefix before a literal match.
    exact = [name for name, draft in items.items() if draft == target]
    if exact:
        guesses = predict(new, history)
        for name in exact:
            candidate = OLD + guesses[name] + END
            assert encoder.encode(candidate).ids == target
            assert normalize("NFC", candidate) == decoded
            raw_match = (
                rendered.endswith(candidate)
                and encoder.encode(rendered[: -len(candidate)]).ids == ids[:j]
            )
            log[name + "_token_hits"] += 1
            log[name + "_raw_mismatches"] += int(not raw_match)
            log[name + "_draft_changed_by_nfc"] += int(candidate != decoded)
    return row


def evaluate(messages, encoder, render):
    """Same forward scan as measure.measure, with an amended scoring call."""
    memory = defaultdict(list)
    counts = Counter()
    turns = output = replaces = ordered = internal = 0
    probes = []

    for i, msg in enumerate(messages):
        if i and msg["role"] == "tool":
            source = observation(messages[i - 1], msg)
            if source is not None:
                memory[source.path].append(source)
        if msg["role"] != "assistant":
            continue
        text = render(msg)
        ids = encoder.encode(text).ids
        hit = propose(iter(ids), memory, encoder)
        turns += 1
        output += len(ids)
        internal += int(STOP_ID in ids[:-1])
        entries = replacements(msg)
        replaces += len(entries)
        ordered += sum(list(entry) == ORDER for entry in entries)
        if hit is not None:
            probes.append(
                audited_event(
                    i, ids, hit, encoder, memory, messages, entries, text, counts
                )
            )
    for key in (
        "would_fail_locked_diagnostic",
        "presence_changed",
        "primary_raw_mismatches",
    ):
        counts["issues_with_" + key] += int(counts[key] > 0)
    return [turns, output, replaces, ordered, internal, probes], counts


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
    stats = Counter(
        {
            k: 0
            for k in (
                "would_fail_locked_diagnostic",
                "presence_changed",
                "presence_lost",
            )
        }
    )
    with duckdb.connect(config={"threads": 1, "memory_limit": "1GB"}) as db:
        stream = db.execute(
            "select repo, instance_id, trajectory from read_parquet(?)", [str(source)]
        )
        while batch := stream.fetchmany(12):
            for repo, issue, messages in batch:
                record, counts = evaluate(messages, encoder, assistant)
                rows.append((digest(repo), digest(issue), record))
                stats.update(counts)
                if len(rows) % 500 == 0:
                    print(split, len(rows), flush=True)
    assert len(rows) == len({r[1] for r in rows}) == SIZES[split][0]
    assert len({r[0] for r in rows}) == SIZES[split][1]
    assert (
        stats["triggers"]
        == stats["checked_against_locked_record"]
        + stats["would_fail_locked_diagnostic"]
    )
    for name in METHODS:
        assert stats[name + "_raw_mismatches"] <= stats[name + "_token_hits"]
    return list(number(rows)), stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("split", choices=SIZES)
    parser.add_argument("out", type=Path)
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    data, checks = ledger(args.root, args.split)
    with args.out.open("x") as out:
        for row in data:
            print(json.dumps(row, separators=(",", ":")), file=out)
    with args.audit.open("x") as out:
        print(json.dumps(checks, indent=2, sort_keys=True), file=out)
    print("Scored", len(data), "issues", flush=True)
