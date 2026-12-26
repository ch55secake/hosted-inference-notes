"""Commit each local routing choice before generating the first reply."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATE = HERE.parent / "research-gate"
OUTPUT = HERE / "routing.json"


def choice(e):
    info = e["search"]
    c = e["confirm"]
    eligible = info["n"] == 1 and not (
        info["worker_timeout"] or info["aborted"] or info["timeouts"]
    )
    assert eligible == (c is not None)
    use = bool(c and c["green"] and c["same"])
    return {
        "id": e["id"],
        "request": not use,
        "confirmed_sha": c["sha"] if use else None,
    }


def write(folder):
    body = (folder / "held.jsonl").read_bytes()
    seal = json.loads((folder / "held.json").read_text())
    assert sha256(body).hexdigest() == seal["digest"]
    decisions = []
    for record in map(json.loads, body.splitlines()):
        e = record["event"]
        assert e["model"] is None
        offer = choice(e)
        assert offer["id"] == record["id"] and offer["request"] == record["need"]
        decisions.append(offer)
    assert len(decisions) == 384 == seal["n"]
    assert seal["sent"] == sum(t["request"] for t in decisions)
    membership = json.loads((GATE / "membership.json").read_text())
    assert [t["id"] for t in decisions] == [m[0] for m in membership["items"]]
    with OUTPUT.open("x") as f:
        print(
            json.dumps({"local": seal, "choices": decisions}, indent=2, sort_keys=True),
            file=f,
        )


def verify():
    manifest = json.loads(OUTPUT.read_text())
    expected = manifest["choices"]
    assert len(expected) == 384 and len({i["id"] for i in expected}) == 384
    assert manifest["local"]["sent"] == sum(t["request"] for t in expected)
    for size in ("7", "4"):
        data = list(
            map(json.loads, (GATE / f"decisions-{size}.jsonl").read_text().splitlines())
        )
        assert [choice(t) for t in data] == expected
        assert [t["model"] is not None for t in data] == [
            e["request"] for e in expected
        ]
    print("Both routing ledgers match the 384 pre-inference choices.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--new", type=Path)
    a = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    if a.new:
        write(a.new)
    else:
        verify()
