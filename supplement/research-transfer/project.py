"""Local projection of two systems on a predeclared set of Zero2Repo cases."""

import argparse
import json
import re
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
DATASET = "Amorth710/Zero2repo_Trajectory"
REVISION = "df4217feaee3921e169986d3b462efe3d50c58d7"
INDEX_URL = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/runs.jsonl"
INDEX_DIGEST = "79524fbd6eefe05d7b875d7124d03ed7faa6ad6939ef1d1a1de78a5aec5abf53"
CASE_DIGEST = "a768d8e76fae2553b4da386d9c3110de8e0aefdaf395ba499206bba6efba5949"
MODELS = {"claude-sonnet-5-5": "S", "claude-opus-5-5": "O"}
TOKEN_KEYS = (
    "input_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "output_tokens",
    "total_tokens",
)
RATES = {"S": (2000, 100, 2500, 10000), "O": (4000, 200, 5000, 20000)}


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def digest(blob):
    return sha256(blob).hexdigest()


def frozen():
    for line in (HERE / "frozen.sha256").read_text().splitlines():
        pin, name = line.split("  ")
        require(
            name in ("protocol.md", "cases.txt")
            and digest((HERE / name).read_bytes()) == pin,
            "frozen files changed",
        )
    labels = (HERE / "cases.txt").read_bytes()
    require(digest(labels) == CASE_DIGEST, "changed case list")
    cases = labels.decode().splitlines()
    require(len(cases) == len(set(cases)) == 50, "wrong case count")
    return cases


def price(code, counts, long=False):
    rates = RATES[code]
    if long:
        rates = (rates[0], rates[1], 2 * rates[0], rates[3])
    return sum(
        price * counts[key] for price, key in zip(rates, TOKEN_KEYS[:-1], strict=True)
    )


def project(row):
    model = row["model"]
    code = MODELS[model]
    require(
        row["requested_model"] == row["resolved_model"] == "anthropic/" + model,
        "unexpected model",
    )
    require(
        row["harness"] == "Claude Code"
        and row["harness_version"] == "2.1.280 (Claude Code)",
        "unexpected harness",
    )
    require(type(row["attempt"]) is int and 1 <= row["attempt"] <= 3, "attempt")
    usage = row["token_usage"]
    require(usage["complete"] is True, "incomplete usage")
    counts = {k: usage[k] for k in TOKEN_KEYS}
    require(all(type(x) is int and x >= 0 for x in counts.values()), "bad token values")
    require(
        sum(counts[k] for k in TOKEN_KEYS[:-1]) == counts["total_tokens"],
        "token accounting",
    )
    reward = row["reward"]
    require(reward in (0, 1), "nonbinary decision")
    seconds = row["solve_seconds"]
    require(
        type(seconds) in (int, Decimal)
        and Decimal(seconds).is_finite()
        and seconds >= 0,
        "invalid time",
    )
    flag = row.get("submitted")
    return {
        "case": row["case"],
        "model": model,
        "code": code,
        "attempt": row["attempt"],
        "reward": int(reward),
        "submitted": flag if type(flag) is bool else None,
        "solve_seconds_decimal": str(seconds),
        **counts,
        "spend": price(code, counts),
        "long": price(code, counts, True),
    }


def selection(blob, cases):
    require(digest(blob) == INDEX_DIGEST, "index drift")
    selected = {}
    for line in blob.splitlines():
        model = re.search(rb'"model"\s*:\s*"(claude-(?:sonnet|opus)-5-5)"', line)
        if not model:
            continue
        label = re.search(rb'"case"\s*:\s*"(case[0-9]{3})"', line)
        if not label or label[1].decode() not in cases:
            continue
        row = json.loads(line, parse_float=Decimal)
        require(
            row["case"] == label[1].decode() and row["model"] == model[1].decode(),
            "ambiguous key",
        )
        item = project(row)
        key = (item["case"], item["code"], item["attempt"])
        require(key not in selected, "duplicate row")
        selected[key] = item
    expected = [
        (case, model, i) for case in cases for model in ("S", "O") for i in (1, 2, 3)
    ]
    require(selected.keys() == set(expected), "incomplete pairing")
    return [selected[k] for k in expected]


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "local", type=Path, help="private directory outside the publication tree"
    )
    args = parser.parse_args()
    require(
        HERE not in args.local.resolve().parents and args.local.resolve() != HERE,
        "write the cache outside the code directory",
    )
    labels = frozen()
    with urlopen(INDEX_URL, timeout=60) as response:
        blob = response.read(10_000_001)
    records = selection(blob, labels)
    output = "".join(encode(x) + "\n" for x in records).encode()
    args.local.mkdir(parents=True, exist_ok=True)
    file = args.local / "selected.jsonl"
    if file.exists():
        require(file.read_bytes() == output, "existing local data differ")
    else:
        file.write_bytes(output)
    print(
        len(records),
        "selected",
        "sha256",
        digest(output),
        "absent submission flags",
        sum(r["submitted"] is None for r in records),
    )


if __name__ == "__main__":
    main()
