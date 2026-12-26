# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5", "tiktoken==0.14.0"]
# ///
"""Post-hoc check of unpadding all eligible OpenHands editor views."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import tiktoken

from inputs import connection, rows
from qwen import Counter as Encoder
from qwen import observation, price
from snapshots import HEADER, read_args

HERE = Path(__file__).resolve().parent
LIMITS = (8192, 16384, 32768, 65536, 131072)


def unpad(content, path):
    """Return a reversible display, or decline an unexpected framing or row."""
    header = HEADER + path + ":\n"
    if not content.startswith(header) or not content.endswith("\n"):
        return None
    new_rows = []
    previous = None
    for row in content[len(header) : -1].split("\n"):
        label, separator, payload = row.partition("\t")
        if (
            not separator
            or not label.isascii()
            or not label.strip().isdigit()
            or len(label) > 12
        ):
            return None
        n = int(label)
        if n < 1 or label != f"{n:6}" or (previous is not None and n != previous + 1):
            return None
        previous = n
        new_rows.append(f"{n}\t{payload}")
    return header + "\n".join(new_rows) + "\n", len(new_rows)


def repad(compact):
    header, _, rows = compact.partition("\n")
    restored = [header]
    for row in rows[:-1].split("\n"):
        number, text = row.split("\t", 1)
        restored.append(f"{int(number):6}\t{text}")
    return "\n".join(restored) + "\n"


def score(msgs, encoder, alternate):
    turns = list(encoder.turns(msgs))
    base = price(turns, encoder.prompt_tail)
    preceding = {t.index: t.prelude for t in turns}
    changed_inputs = {}
    c = Counter(issues=1, calls=base.calls)
    for i, m in enumerate(msgs):
        if m["role"] != "tool" or not m["content"].startswith(HEADER):
            continue
        c["numbered_candidates"] += 1
        args = read_args(msgs, i)
        if i + 1 not in preceding:
            c["no_next_assistant"] += 1
            continue
        if not args or "\n" in args["path"]:
            c["unexpected_call"] += 1
            continue
        original = m["content"]
        modified = unpad(original, args["path"])
        if not modified:
            c["unexpected_body"] += 1
            continue
        compact, n = modified
        assert repad(compact) == original
        digits = Counter(
            len(row.partition("\t")[0]) for row in compact.split("\n")[1:-1]
        )
        expected = sum(min(2, max(6 - d, 0)) * count for d, count in digits.items())
        for d, count in digits.items():
            c[f"digits_{d}"] += count
        c["rule_savings"] += expected
        c["views"] += 1
        c["rows"] += n
        c["clipped"] += int("<response clipped>" in original)
        c["removed_spaces"] += len(original) - len(compact)
        a = encoder.obs(original)
        b = encoder.obs(compact)
        assert a == preceding[i + 1]
        c["old_qwen"] += a
        c["new_qwen"] += b
        c["qwen_increases"] += int(b > a)
        c["qwen_ties"] += int(b == a)
        a2 = len(alternate.encode_ordinary(observation([original])))
        b2 = len(alternate.encode_ordinary(observation([compact])))
        c["old_o200k"] += a2
        c["new_o200k"] += b2
        c["o200k_increases"] += int(b2 > a2)
        c["o200k_ties"] += int(b2 == a2)
        c["qwen_rule_misses"] += int(a - b != expected)
        c["o200k_rule_misses"] += int(a2 - b2 != expected)
        changed_inputs[i + 1] = b
    c["issues_views"] += int(bool(changed_inputs))
    modified = price(turns, encoder.prompt_tail, changed_inputs)
    for k, led in (("old", base), ("new", modified)):
        c[k + "_warm10"] += led.units10()
        c[k + "_cold10"] += led.units10(read10=10)
        c[k + "_fresh"] += led.fresh
        c[k + "_cached"] += led.cached
        c[k + "_output"] += led.output
    assert base.output == modified.output and base.calls == modified.calls
    c["gain10"] += base.units10() - modified.units10()
    c["positive"] += int(c["gain10"] > 0)
    c["negative"] += int(c["gain10"] < 0)
    for cap in LIMITS:
        c[f"over_{cap}"] += int(base.fresh > cap)
        c[f"recovered_{cap}"] += int(modified.fresh <= cap < base.fresh)
        c[f"lost_{cap}"] += int(base.fresh <= cap < modified.fresh)
    return c


def analyze(root, split):
    encoder = Encoder(root)
    other = tiktoken.get_encoding("o200k_base")
    counts = Counter()
    groups = defaultdict(Counter)
    with connection() as db:
        q = db.execute(
            "select repo,trajectory from read_parquet(?)",
            [str(root / f"{split}.parquet")],
        )
        for repo, msgs in rows(q):
            c = score(msgs, encoder, other)
            counts.update(c)
            groups[repo].update(c)
    expected = json.loads((HERE / f"replay-{split}.json").read_text())["counts"]
    for label in ("warm10", "cold10", "fresh", "cached", "output"):
        assert expected["base_" + label] == counts["old_" + label]
    assert (
        expected["issues"] == counts["issues"]
        and expected["base_calls"] == counts["calls"]
    )
    x = np.asarray(
        [[groups[k]["gain10"], groups[k]["old_warm10"]] for k in sorted(groups)]
    )
    rng = np.random.default_rng(251226)
    draws = []
    for _ in range(100):
        n, d = x[rng.integers(0, len(x), size=(100, len(x)))].sum(axis=1).T
        draws.extend(n / d)
    return {
        "counts": counts,
        "warm_saving_fraction_interval": np.quantile(draws, [0.025, 0.975]).tolist(),
    }


if __name__ == "__main__":
    results = {}
    for split in ("dev", "test"):
        results[split] = analyze(Path(sys.argv[1]), split)
        print(split, results[split]["counts"]["views"], flush=True)
    (HERE / "gutters.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n"
    )
