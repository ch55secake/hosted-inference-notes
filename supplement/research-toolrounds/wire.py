# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5", "tiktoken==0.14.0"]
# ///
"""Separate the effects of truthful labels, a compact gutter and a shorter notice."""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import tiktoken

import qwen
from coordinates import current, historical_prefix, load_notice, mapping
from lineview import LIMIT, NOTICE_LENGTH, lines, show
from snapshots import HEADER, cases, snapshot_id

HERE = Path(__file__).resolve().parent


def displays(text, marker):
    original = current(text, marker)
    corrected = show(text, wire_notice=marker)
    native_rows = lines(original)
    fixed_rows = lines(corrected)
    assert len(native_rows) == len(fixed_rows)
    # Independent calculation using the retained tail's character offset,
    # rather than the number of omitted newlines used by lineview.show.
    left = (LIMIT - len(marker) + 1) // 2
    right = len(text) - (LIMIT - len(marker)) // 2
    pivot = 1 + text[:left].count("\n")
    next_after_cut = 2 + text[:right].count("\n")
    unfixed = []
    for i, (before, after) in enumerate(zip(native_rows, fixed_rows), 1):
        index, row = before.split("\t", 1)
        assert int(index) == i
        expected = i if i < pivot else next_after_cut + (i - pivot - 1)
        label = "   ..." if i == pivot else f"{expected:6}"
        assert after == label + "\t" + row
        unfixed.append(f"{i}\t{row}\n")
    compact = show(text, wire_notice=marker, compact=True)
    short = show(text, compact=True)
    assert mapping(corrected) == mapping(compact) == mapping(short)
    return {
        "sdk": original,
        "patch": corrected,
        "compact_wrong": "".join(unfixed),
        "compact_patch": compact,
        "compact_short": short,
    }


def score(root, split, ledger):
    marker = load_notice(root)
    assert len(marker) == NOTICE_LENGTH
    original = json.loads((HERE / f"replay-{split}.json").read_text())["counts"]
    encoder = qwen.Counter(root)
    other = tiktoken.get_encoding("o200k_base")
    manifests = json.loads((HERE / "snapshots.json").read_text())
    counts = defaultdict(Counter)
    tasks = repos = 0
    seen = set()
    for repo, issue, msgs, _, url in cases(root, split):
        if issue not in ledger:
            continue
        r = ledger[issue]
        assert url and r["key"] == snapshot_id(url)
        key = r["key"]
        data = (root / "source" / key).read_bytes()
        assert hashlib.sha256(data).hexdigest() == manifests[key]
        text = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        header = HEADER + r["requested"] + ":\n"
        old_output = msgs[r["index"]]["content"]
        assert old_output == historical_prefix(text, r["requested"], marker)
        hist = encoder.obs(old_output)
        variants = displays(text, marker)
        future = sum(m["role"] == "assistant" for m in msgs[r["index"] + 1 :])
        tasks += 1
        seen.add(repo)
        q0 = encoder.obs(header + variants["sdk"])
        # Keep wrappers fixed to isolate the alternate tokenizer effect.
        o0 = len(other.encode_ordinary(qwen.observation([header + variants["sdk"]])))
        for name, body in variants.items():
            c = counts[name]
            q = encoder.obs(header + body)
            o = len(other.encode_ordinary(qwen.observation([header + body])))
            c["body_chars"] += len(body)
            c["body_utf8_bytes"] += len(body.encode())
            c["qwen"] += q
            c["o200k"] += o
            c["qwen_increases"] += int(q > q0)
            c["o200k_increases"] += int(o > o0)
            c["qwen_max_change"] = max(
                c["qwen_max_change"] if "qwen_max_change" in c else q - q0, q - q0
            )
            c["body_longer"] += int(len(body) > len(variants["sdk"]))
            c["new_delta"] += int(future > 0) * (q - hist)
            c["cached_delta"] += max(0, future - 1) * (q - hist)
    repos = len(seen)
    assert tasks == sum(r["split"] == split for r in ledger.values())
    for c in counts.values():
        c["whole_warm10"] = (
            original["base_warm10"] + 10 * c["new_delta"] + c["cached_delta"]
        )
        c["whole_cold10"] = original["base_cold10"] + 10 * (
            c["new_delta"] + c["cached_delta"]
        )
    return {"files": tasks, "repositories": repos, "variants": counts}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    path = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "matches-all.jsonl"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest == "4be93e28dcc2fdd9b7d0b898700e0818b1d7170628e7ffa22b00b7e9cab6fff4"
    data = [json.loads(line) for line in path.read_text().splitlines()]
    ledger = {r["issue"]: r for r in data}
    assert len(ledger) == len(data) == 1865
    output = {"ledger_sha256": digest}
    for split in ("dev", "test"):
        output[split] = score(root, split, ledger)
        print(split, output[split]["files"], flush=True)
    (HERE / "wire.json").write_text(json.dumps(output, sort_keys=True, indent=2) + "\n")
