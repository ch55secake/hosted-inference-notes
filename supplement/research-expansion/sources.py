"""Pin the public metadata of eligible HalfToken trial cells. No prompts or programs."""

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
HF = "bb24d8824d322d53b4e2de9e6297bc777a02b251"
REPO = "9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e"
HF_SHA = "ac62544f27b6654be47d014b1c2b6de036ae0aad349391ac2160b3f37ec1508c"
LABEL_SHA = "7c5320cee95247416eb30ba3d4d484ba658f468384a130dfcd94325c9aeec3bf"
SONNET = "claude-sonnet-5-6"
OPUS = "claude-opus-5-6"
INDEX = {
    "swe-streams.ndjson": (SONNET, 300, "e6b2cf13375845de43555c99cc7ebd9166b599c6"),
    "swe-opus.ndjson": (OPUS, 149, "8f6f37faf0a2547933e150b9e56f5f5a38731148"),
    "swe-concise.ndjson": (SONNET, 160, "66bc304aec3c8e2f0144450e7fdc756753c9094c"),
    "swe-builder.ndjson": (SONNET, 150, "be28d4d2d155d3389cd9fff8bef4fc76c0eb0623"),
}
ARMS = ("stock", "slimskills")
KEYS = ("source", "task", "pair", "arm", "repo", "order", "shard", "model", "claude")
FIELD = re.compile(rb'"(arm|task|source)"\s*:\s*"([A-Za-z0-9_.-]+)"')


def check(condition, note):
    if not condition:
        raise ValueError(note)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ids():
    data = (HERE / "eligible.txt").read_bytes()
    check(sha(data) == LABEL_SHA, "eligible task list changed")
    tasks = data.decode("ascii").splitlines()
    check(len(tasks) == 75 and tasks == sorted(set(tasks)), "task cardinality")
    return tasks


def read(url):
    req = Request(url, headers={"User-Agent": "HalfToken-public-metadata/1.0"})
    with urlopen(req, timeout=60) as f:
        blob = f.read(2_000_001)
    check(len(blob) < 2_000_001, "oversized data source")
    return blob


def extract(blob, source=None):
    tasks = set(ids())
    design = {}
    for line in blob.splitlines():
        tags = {k.decode(): v.decode() for k, v in FIELD.findall(line)}
        if tags.get("task") not in tasks or tags.get("arm") not in ARMS:
            continue
        s = source or tags.get("source")
        if s not in INDEX:
            continue
        r = json.loads(line)
        target = INDEX[s][0]
        if source:
            check(r["models"] == [target], "source model usage mismatch")
            r.update(source=s, model=target)
        check(r["model"] == target and r["source"] == s and r["suite"] == "swe", "system mismatch")
        check(
            r["claude"] == "2.1.358" and r["repo"] in ("sympy", "django"),
            "CLI or repository mismatch",
        )
        check(
            r["task"] == tags["task"]
            and r["arm"] == tags["arm"]
            and r["task"].startswith(r["repo"] + "__"),
            "metadata conflict",
        )
        check(type(r["pair"]) is int and type(r["order"]) is int, "bad round or order")
        check(r.get("shard") is None or type(r["shard"]) is int, "invalid shard")
        key = (s, r["task"], r["pair"], r["arm"])
        check(key not in design, "duplicate design key")
        design[key] = tuple(r.get(k) for k in KEYS)
    return design


def hf():
    url = f"https://huggingface.co/datasets/mertdurukan/halftoken-runs/resolve/{HF}/runs.jsonl"
    blob = read(url)
    check(
        sha(blob) == HF_SHA and len(blob) == 1443024 and len(blob.splitlines()) == 2791,
        "wrong dataset revision",
    )
    return blob


def original(source):
    check(source in INDEX, "source not in design")
    blob = read(f"https://raw.githubusercontent.com/mertdurukan/halftoken/{REPO}/bench/{source}")
    tag = b"blob " + str(len(blob)).encode() + b"\x00"
    check(
        hashlib.sha1(tag + blob, usedforsecurity=False).hexdigest() == INDEX[source][2],
        "upstream blob digest",
    )
    return blob


def confirm(data):
    all_rows = extract(data)
    check(Counter(k[0] for k in all_rows) == {s: v[1] for s, v in INDEX.items()}, "trial counts")
    for source in INDEX:
        rows = extract(original(source), source)
        check(
            rows == {k: v for k, v in all_rows.items() if k[0] == source},
            "source metadata disagrees",
        )
    return all_rows


def serialize(rows):
    return "".join(
        json.dumps(rows[key], separators=(",", ":")) + "\n" for key in sorted(rows)
    ).encode()


if __name__ == "__main__":
    table = confirm(hf())
    print(len(table), sha(serialize(table)))
