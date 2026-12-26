"""Learn the secondary rates on paper 15 alone. No evaluation input is read."""

import json
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from selector import Prior, first, fit, gate, rate

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "research-splice" / "test.jsonl"
PROBE = HERE.parent / "research-retry" / "probe.jsonl"
OLD_SHA = "f1ea801853d23abd613db5dd8bfa00dacb3668342773223c4cd381a110003c4a"
PROBE_SHA = "c7917744eab9b74c4c46797baab791d49902c4c8aa668cbcab7f670bc088398f"
MODEL_SHA = "edac6d2a2fecce6bb63f451983e4c9947785c3eaec8568acae2fe5f4c510a60d"


@dataclass(frozen=True)
class Example:
    group: str
    prior: Prior
    repeat: bool
    accepted: bool
    output: int


def read(path, expected):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == expected
    return list(map(json.loads, raw.splitlines()))


def examples():
    rows = [r for r in read(OLD, OLD_SHA) if "retry" in r["calls"]]
    tests = [r for r in read(PROBE, PROBE_SHA) if r["part"] == "test"]
    assert len(rows) == 180 and len({r["group"] for r in rows}) == 100
    for e, check in zip(rows, tests, strict=True):
        assert check["id"] == e["id"] and check["snapshot"] == MODEL_SHA
        x = e["calls"]["rewrite"]
        y = e["calls"]["retry"]
        initial = e["meta"]["rewrite"]
        assert not initial["green"] and check["before_sha"] == x["answer_sha"]
        assert check["prompt_sha"] == y["prompt_sha"] and check["input"] == y["input"]
        rpt = x["answer_sha"] == y["answer_sha"]
        b = check["verification"]
        if b:
            assert 2 <= b["draft"] <= 512 and 0 <= b["prefix"] <= b["draft"]
            assert b["match"] is (b["draft"] == b["prefix"])
        hit = bool(b and b["match"] and b["gap"] >= 0.5)
        assert not hit or rpt
        yield Example(e["group"], first(x, initial["sha"]), rpt, hit, y["output"])


def describe(data):
    row = Counter()
    for e in data:
        row.update(
            n=1,
            original_tokens=e.prior.output,
            feedback_tokens=e.output,
            repeated=int(e.repeat),
            accepted=int(e.accepted),
            covered_feedback_tokens=e.output * int(e.accepted),
        )
    return dict(row)


def benchmark(data):
    """Prediction on engineering examples only. Leave out all retries of a problem."""
    grouped = {}
    errors = Counter()
    for e in data:
        if e.group not in grouped:
            others = [x for x in data if x.group != e.group]
            counts = fit((x.prior, x.accepted) for x in others)
            overall = Fraction(1 + sum(x.accepted for x in others), 2 + len(others))
            grouped[e.group] = (counts, overall)
        counts, overall = grouped[e.group]
        predicted = rate(e.prior, counts)
        errors.update(
            always_yes_correct_repeat=int(e.repeat),
            always_no_correct_repeat=int(not e.repeat),
            gate_correct_repeat=int(gate(e.prior) == e.repeat),
            always_yes_correct_guard=int(e.accepted),
            gate_correct_guard=int(gate(e.prior) == e.accepted),
            smoothed_guard_squared_error=(predicted - int(e.accepted)) ** 2,
            constant_guard_squared_error=(overall - int(e.accepted)) ** 2,
        )
    result = {}
    for k, v in errors.items():
        if k.endswith("_error"):
            result[k] = float(v / len(data))
        else:
            result[k] = v
    return result


def train():
    data = list(examples())
    result = {
        "overall": describe(data),
        "gate_check": describe(e for e in data if gate(e.prior)),
        "gate_ordinary": describe(e for e in data if not gate(e.prior)),
        "groups": len({e.group for e in data}),
        "counts": fit((e.prior, e.accepted) for e in data),
        "development": benchmark(data),
    }
    assert result["overall"]["repeated"] == 137
    assert result["overall"]["accepted"] == 110
    return result


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the input checks")
    print(json.dumps(train(), sort_keys=True, indent=2))
