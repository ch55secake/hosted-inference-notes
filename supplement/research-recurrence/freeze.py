"""Seal routes from prior calls. No code path opens a paper 20 outcome."""

import argparse
import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from selector import Prior, first, freeze

HERE = Path(__file__).resolve().parent
GATE = HERE.parent / "research-gate"
SIZES = ("7", "4")
SEED = "repeat-feedback-261220/"
TRANSFER = 24
DEV_SHA = "99cc930ed35dc28e1f9d9c83e9b6e475e38aef4f71235130670df1e292cc18be"


@dataclass(frozen=True)
class Start:
    key: int
    before_sha: str
    feature: Prior


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def read(path):
    return json.loads(path.read_bytes())


def project(row):
    # Do not inspect the first study's alternative searches, earlier budget
    # answers, grades, transaction times, or feedback. Extract only the
    # unconditional rewrite from the initial request or its shadow.
    initial = row["model"]
    shadow = row["shadow"]
    assert (initial is None) != (shadow is None)
    previous = initial or shadow
    assert type(previous["green"]) is bool
    if previous["green"]:
        return None
    return Start(
        row["id"],
        previous["call"]["answer_sha"],
        first(previous["call"], previous["sha"]),
    )


def disjoint():
    new = read(GATE / "membership.json")["items"]
    old = read(HERE.parent / "research-splice" / "membership.json")
    earlier = [record for split in ("dev", "test") for record in old[split]["items"]]
    for j in (0, 1):
        values = {r[j] for r in new}
        assert len(new) == len(values) == 384
        assert values.isdisjoint(r[j] for r in earlier)
    return [row[0] for row in new]


def starts(size):
    assert size in SIZES
    prev = read(GATE / "choices.json")[size]
    raw = (GATE / f"decisions-{size}.jsonl").read_bytes()
    rows = list(map(json.loads, raw.splitlines()))
    assert prev["decisions"] == sha256(encode(rows).encode()).hexdigest()
    assert [e["id"] for e in rows] == disjoint()
    cases = [case for row in rows if (case := project(row)) is not None]

    def order(case):
        return sha256(f"{SEED}order/{size}/{case.key}".encode()).digest()

    cases.sort(key=order)
    return cases if size == "7" else cases[:TRANSFER]


def routes(size):
    path = HERE / "development.json"
    assert digest(path) == DEV_SHA
    counts = read(path)["counts"]
    cases = starts(size)
    encoded = freeze([case.feature for case in cases], counts)
    return [[case.key, *data] for case, data in zip(cases, encoded, strict=True)]


def encoded_routes(size):
    return "".join(encode(data) + "\n" for data in routes(size)).encode()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions to verify the prior ledgers")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("size", choices=SIZES)
    args = parser.parse_args()
    print(encoded_routes(args.size).decode(), end="")
