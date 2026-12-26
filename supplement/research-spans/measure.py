# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "tiktoken==0.14.0"]
# ///
"""Measure all retained edit representations. No archived command is executed."""

import argparse
import json
import os
from collections import Counter
from hashlib import sha256
from pathlib import Path

import codec
import cohort

import qwen  # isort: skip

O200K_FILE = "fb374d419588a4632f3f557e76b4b70aebbca790"
O200K_HASH = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"


def get_second():
    # Do not fall back to network retrieval.
    import tiktoken

    path = Path(os.environ["TIKTOKEN_CACHE_DIR"]) / O200K_FILE
    assert sha256(path.read_bytes()).hexdigest() == O200K_HASH
    return tiktoken.get_encoding("o200k_base")


def order_key(name):
    return sha256(name.encode()).digest()


def fill(message, prose, args):
    func = {"name": cohort.EDITOR, "arguments": json.dumps(args, ensure_ascii=False)}
    call = dict(message["tool_calls"][0], function=func)
    return dict(message, content=prose, tool_calls=[call])


def apply(text, old, new):
    assert cohort.unique(text, old) >= 0
    return text.replace(old, new, 1).encode()


def verify(messages, i, args, snap, packets, shortened, position):
    # Recover both strings, prose and original serialized arguments including
    # field order. Envelope IDs and other metadata are copied without charge,
    # just as in the fixed rendering. Apply each event on its own base.
    original = messages[i]
    old = args["old_str"]
    new = args["new_str"]
    expected = (snap.text[:position] + new + snap.text[position + len(old) :]).encode()
    mapped = snap.mapped_result(old, new)
    assert expected == apply(snap.text, old, new)
    assert snap.offset(position) == snap.interval(old)[0]
    for name, data in packets.items():
        prose, result = codec.unpack(
            data,
            snap if name in codec.BOUND + codec.DIAGNOSTIC else None,
            old_blob=old.encode() if name in codec.BLOB else None,
            allow_unbound=name in codec.DIAGNOSTIC,
        )
        assert fill(original, prose, result) == original
        assert result == args
        a, b = result["old_str"], result["new_str"]
        assert expected == apply(snap.text, a, b)
        assert mapped == snap.mapped_result(a, b)
    a, b = shortened["old_str"], shortened["new_str"]
    assert expected == apply(snap.text, a, b)
    return int(mapped != snap.mapped_result(a, b))


def measure_event(q, second, snap, messages, turns, which, edit, seen):
    i, args, position = edit
    k = which[i]
    turn = turns[k]
    future = len(turns) - k - 1
    msg = messages[i]
    prose = msg["content"]
    old = args["old_str"]
    new = args["new_str"]
    packets, shortened, (left, right) = codec.prepare(snap, prose, args)
    raw_mismatch = verify(messages, i, args, snap, packets, shortened, position)
    alt = fill(msg, prose, shortened)
    native = qwen.HEADER + qwen.assistant(msg) + "\n"
    short = qwen.HEADER + qwen.assistant(alt) + "\n"
    receipt = qwen.observation([messages[i + 1]["content"]])
    records = {"native": native, **packets, "shortened": short}
    assert tuple(records) == codec.ALL
    base = q.encoder.encode(native).ids
    header = q.encoder.encode(qwen.HEADER).ids
    assert len(base) == turn.history == len(header) + turn.completion + 1
    assert base[len(header) : -1] == q.encoder.encode(qwen.assistant(msg)).ids
    q_receipt = q.count(receipt)
    o_receipt = len(second.encode_ordinary(receipt))
    prelude = turns[k + 1].prelude if future else 0
    if future:
        assert turns[k + 1].index == i + 2 and prelude == q_receipt
    lengths = []
    for name, record in records.items():
        ids = q.encoder.encode(record).ids
        assert ids[: len(header)] == header
        oids = second.encode_ordinary(record)
        # A tokenized transport must still recover the exact packet.
        if name in packets:
            assert q.encoder.decode(ids, skip_special_tokens=False) == record
            assert second.decode(oids) == record
        joint_q = q.count(record + receipt)
        joint_o = len(second.encode_ordinary(record + receipt))
        assert joint_q == len(ids) + q_receipt
        lost = max(0, len(base) - 1 - codec.common(base, ids))
        lengths.append(
            [len(ids), len(oids), joint_q, joint_o, len(record.encode()), lost]
        )
    truncated = int(position + len(old) > 16000)
    first = int(old not in seen)
    seen.add(old)
    a, b = snap.interval(old)
    return [
        k,
        future,
        prelude,
        q_receipt,
        o_receipt,
        turn.completion,
        len(old.encode()),
        len(new.encode()),
        len(old),
        len(new),
        left,
        right,
        int(b"\r" in snap.raw[a:b]),
        raw_mismatch,
        truncated,
        first,
        lengths,
    ]


def rows(root, split):
    q = qwen.Counter(root)
    second = get_second()
    result = {}
    totals = Counter()
    assert qwen.HEADER == codec.HEADER
    for repo, issue, messages, stats, evidence in cohort.population(root, split):
        turns = list(q.turns(messages))
        base = qwen.price(turns, q.prompt_tail)
        totals.update(
            base_fresh=base.fresh,
            base_cached=base.cached,
            base_output=base.output,
            base_calls=base.calls,
            base_warm10=base.units10(),
            base_cold10=base.units10(10),
        )
        events = []
        nbytes = 0
        if evidence and evidence[2]:
            raw, text, edits = evidence
            snap = codec.Snapshot(edits[0][1]["path"], raw)
            assert snap.text == text
            nbytes = len(raw)
            which = {v.index: k for k, v in enumerate(turns)}
            seen = set()
            for edit in edits:
                events.append(
                    measure_event(q, second, snap, messages, turns, which, edit, seen)
                )
        assert len(events) == stats["unique"]
        key = order_key(repo), order_key(issue)
        assert key not in result
        result[key] = [
            base.calls,
            base.fresh,
            base.cached,
            base.output,
            base.output - turns[-1].completion,
            q.prompt_tail,
            int(evidence is not None),
            stats["requested"],
            stats["accepted"],
            nbytes,
            events,
        ]
    expected = json.loads((cohort.EARLIER / f"replay-{split}.json").read_text())[
        "counts"
    ]
    assert all(expected[k] == v for k, v in totals.items())
    repos = {}
    for (repo, _), data in sorted(result.items()):
        yield [repos.setdefault(repo, len(repos)), *data]


def main():
    if not __debug__:
        raise RuntimeError("Assertions are required")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("split", choices=["dev", "test"])
    p.add_argument("ledger", type=Path)
    args = p.parse_args()
    ledger = list(rows(args.root, args.split))
    print(len(ledger), sum(len(row[-1]) for row in ledger))
    out = "".join(
        json.dumps(row, separators=(",", ":")) + "\n" for row in ledger
    ).encode()
    args.ledger.write_bytes(out)
    print(sha256(out).hexdigest(), args.ledger)


if __name__ == "__main__":
    main()
