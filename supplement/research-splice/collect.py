"""Export the adjudicated records without programs, prompts, inputs or outputs."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

from experiment import rows, save

HERE = Path(__file__).resolve().parent
WORD = re.compile(r"(?:[0-9a-f]{64}|stop|length|p[0-9]+|[a-z][a-z\-]{0,16})")


def check_values(data):
    if isinstance(data, dict):
        for item in data.values():
            check_values(item)
    elif isinstance(data, (list, tuple)):
        for item in data:
            check_values(item)
    elif isinstance(data, str):
        if not WORD.fullmatch(data):
            raise ValueError("Unexpected string in exported ledger")
    elif data is not None and type(data) not in (int, float, bool):
        raise ValueError("Unexpected field")


def collect(root, part):
    m = json.loads((HERE / "membership.json").read_text())[part]
    for key in ("labels", "tasks"):
        assert (
            m[key + "_sha"]
            == sha256((root / (key + ".jsonl")).read_bytes()).hexdigest()
        )
    data = rows(root / "ledger.jsonl")
    local = rows(root / "effects.jsonl")
    second = rows(root / "second-ledger.jsonl") if part != "dev" else []
    assert [r["id"] for r in second] == (
        [r["id"] for r in data if not r["meta"]["rewrite"]["green"]]
        if part != "dev"
        else []
    )
    retries = {r["id"]: r for r in second}
    fixed = rows(root / "fixed.jsonl") if part != "he" else []
    assert not fixed or [r["id"] for r in fixed] == [r["id"] for r in data]
    fixed = {r["id"]: r for r in fixed}
    public = []
    for t, r, l, item in zip(
        rows(root / "tasks.jsonl"), data, local, m["items"], strict=True
    ):
        k = t["id"]
        assert k == r["id"] == l["id"] == item[0]
        assert item[1] == t.get("group", k)
        r.update(
            group=item[1], lines=item[2], examples=bool(t["examples"]), local=l["meta"]
        )
        if part == "he":
            r["fixed"] = dict(valid=True, green=r.pop("ref_visible"), **r.pop("ref"))
        else:
            r["fixed"] = fixed[k]
        if k in retries:
            r["calls"]["retry"] = retries[k]["call"]
            r["meta"]["retry"] = retries[k]["meta"]
        check_values(r)
        public.append(r)
    return public


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("part", choices=["dev", "test", "he"])
    p.add_argument("root", type=Path)
    p.add_argument("destination", type=Path)
    a = p.parse_args()
    data = collect(a.root, a.part)
    save(a.destination, data)
    print(len(data), "cases", sum(len(r["calls"]) for r in data), "calls")
