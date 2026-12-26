"""Bind the 4B transfer count to completion time of the full 7B run."""

import argparse
import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from dialog import HERE, NAMES, sequence

RECEIPT = HERE / "allocation.json"
CUTOFFS = ((9, 192), (13, 128), (17, 64), (19, 32), (20, 16))


def count(stamp):
    assert stamp.tzinfo is not None
    for minute, n in CUTOFFS:
        if stamp <= datetime(2026, 12, 26, 5, minute, tzinfo=timezone.utc):
            return n
    return 0


def receipt(journal):
    index = json.loads((HERE / "final/preflight.json").read_bytes())["7"]["test"]
    assert len(index) == 192
    data = journal.read_bytes()
    assert data.endswith(b"\n")
    for (context, method), line in zip(sequence(index), data.splitlines(), strict=True):
        r = json.loads(line)
        assert r["key"] == context["key"] and r["method"] == method
        assert r["prompt_sha"] == context["prompt_sha"] and r["threshold"] == 1.0
    stamp = datetime.fromtimestamp(journal.stat().st_mtime, timezone.utc)
    return dict(
        utc=stamp.isoformat(),
        journal_sha=sha256(data).hexdigest(),
        primary=len(index),
        transfer=count(stamp),
    )


def read(path=RECEIPT):
    r = json.loads(path.read_bytes())
    assert r["primary"] == 192
    assert len(r["journal_sha"]) == 64 and int(r["journal_sha"], 16) >= 0
    assert r["transfer"] == count(datetime.fromisoformat(r["utc"]))
    return r["transfer"]


def prefix(data, n):
    assert len(data) == len({r["key"] for r in data}) == 192
    assert n in {0, *(value for _, value in CUTOFFS)}
    ordered = list(sequence(data))[:: len(NAMES)]
    return [record for record, _ in ordered[:n]]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("journal", type=Path, nargs="?")
    a = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    if a.journal:
        data = receipt(a.journal)
        if RECEIPT.exists():
            assert json.loads(RECEIPT.read_bytes()) == data
        else:
            with RECEIPT.open("x") as stream:
                print(json.dumps(data, sort_keys=True, indent=2), file=stream)
    print(read())
