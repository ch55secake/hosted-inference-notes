"""Project two systems' solve time, grade and token counters. No price fields."""

import argparse
import json
import re
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen

from project import HERE, INDEX_DIGEST, INDEX_URL, digest, encode, frozen, require


def project(row):
    model = row["model"]
    if model == "claude-sonnet-5-5":
        code = "S"
        labels = {"anthropic/" + model}
        require(
            row["harness"] == "Claude Code"
            and row["harness_version"] == "2.1.280 (Claude Code)",
            "unexpected Sonnet harness",
        )
    else:
        require(model == "gpt-6.3-astra", "wrong model")
        code = "A"
        labels = {model, "openai/" + model}
    require(
        row["requested_model"] in labels and row["resolved_model"] in labels,
        "unexpected requested or resolved model",
    )
    require(type(row["attempt"]) is int and 1 <= row["attempt"] <= 3, "bad slot")
    require(row["reward"] in (0, 1), "nonbinary final reward")
    seconds = row.get("solve_seconds")
    if (
        type(seconds) not in (Decimal, int)
        or not Decimal(seconds).is_finite()
        or seconds < 0
    ):
        seconds = None
    use = row.get("token_usage") or {}

    def count(key):
        x = use.get(key)
        return x if use.get("complete") is True and type(x) is int and x >= 0 else None

    flag = row.get("submitted")
    return {
        **{
            k: row[k]
            for k in (
                "case",
                "model",
                "attempt",
                "harness",
                "harness_version",
                "requested_model",
                "resolved_model",
            )
        },
        "reward": int(row["reward"]),
        "submitted": flag if type(flag) is bool else None,
        "code": code,
        "solve_seconds_decimal": str(seconds) if seconds is not None else None,
        "output_tokens": count("output_tokens"),
        "total_tokens": count("total_tokens"),
    }


def selected(blob, cases):
    require(digest(blob) == INDEX_DIGEST, "wrong source revision")
    rows = {}
    for line in blob.splitlines():
        who = re.search(rb'"model"\s*:\s*"(claude-sonnet-5-5|gpt-6\.3-astra)"', line)
        if not who:
            continue
        tag = re.search(rb'"case"\s*:\s*"(case[0-9]{3})"', line)
        if not tag or tag[1].decode() not in cases:
            continue
        item = project(json.loads(line, parse_float=Decimal))
        require(
            item["case"] == tag[1].decode() and item["model"] == who[1].decode(),
            "ambiguous record",
        )
        key = (item["case"], item["code"], item["attempt"])
        require(key not in rows, "duplicate slot")
        rows[key] = item
    design = [(c, s, j) for c in cases for s in ("S", "A") for j in (1, 2, 3)]
    require(set(design) == rows.keys(), "missing or unexpected slot")
    return [rows[x] for x in design]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("local", type=Path)
    args = parser.parse_args()
    require(
        HERE not in args.local.resolve().parents and args.local.resolve() != HERE,
        "local cache must stay outside the code directory",
    )
    for line in (HERE / "astra.sha256").read_text().splitlines():
        pin, name = line.split("  ")
        require(
            name in ("protocol.md", "cases.txt", "astra.md")
            and digest((HERE / name).read_bytes()) == pin,
            "changed plan",
        )
    cases = frozen()
    with urlopen(INDEX_URL, timeout=60) as response:
        rows = selected(response.read(10_000_001), cases)
    data = "".join(encode(r) + "\n" for r in rows).encode()
    args.local.mkdir(parents=True, exist_ok=True)
    target = args.local / "timing-selected.jsonl"
    if target.exists():
        require(target.read_bytes() == data, "changed local projection")
    else:
        target.write_bytes(data)
    print(len(rows), "rows", digest(data))


if __name__ == "__main__":
    main()
