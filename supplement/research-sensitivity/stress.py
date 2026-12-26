"""Check whole-draft verification costs without the original analysis modules."""

import argparse
import json
from dataclasses import dataclass
from math import ceil, expm1, isclose, log
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRAFT = ROOT / "research-draft"
RETRY = ROOT / "research-retry"
GAPS = (0, 0.25, 0.5, 1, 2)


def read(path):
    return list(map(json.loads, path.read_bytes().splitlines()))


def limit(n, mistakes):
    return 100 * -expm1(log(0.05) / n) if n and not mistakes else None


@dataclass(frozen=True)
class Pair:
    reference: int
    verified: int
    common_prefill: int
    first: bool
    accepted: bool
    agreed: bool
    block_gap: float | None
    draft_agrees: bool

    @property
    def delta(self):
        return self.reference - self.verified


def one(paper, rows):
    if paper == 19:
        id_, field, baseline, probe, txt, pre = (
            "key",
            "method",
            "serial",
            "complete",
            "text_sha",
            "prefill_ns",
        )
        threshold = 1.0
    elif paper == 20:
        id_, field, baseline, probe, txt, pre = (
            "id",
            "arm",
            "ordinary",
            "verify",
            "answer_sha",
            "pre_ns",
        )
        threshold = 0.5
    else:
        raise ValueError(paper)
    assert len({r[id_] for r in rows}) == 1
    methods = [r[field] for r in rows]
    assert len(set(methods)) == len(methods)
    a, b = methods.index(baseline), methods.index(probe)
    control, check = rows[a], rows[b]
    for k in ("threshold", "input", "prompt_sha"):
        assert control[k] == check[k]
    assert check["threshold"] == threshold
    agreed = all(
        control[k] == check[k] for k in ("output", "stopped", "token_sha", txt)
    )
    block = check["block"]
    match = bool(block and block["match"])
    gap = block["gap"] if match else None
    accepted = check["accepted"] if paper == 20 else block["accepted"]
    assert accepted == (match and gap >= threshold)
    draft = check["proposal_sha"] if paper == 19 else (block and block["candidate_sha"])
    possible = bool(match and draft == control["token_sha"])
    if accepted:
        assert check["token_sha"] == draft
    for r in (control, check):
        assert r["total_ns"] == r[pre] + r["decode_ns"] > 0
    return Pair(
        control["total_ns"],
        check["total_ns"],
        control[pre] + check["decode_ns"],
        b < a,
        accepted,
        agreed,
        gap,
        possible,
    )


def get(paper, size, split="test"):
    assert size in ("7", "4")
    if paper == 19:
        rows = read(DRAFT / f"actions-{split}-{size}.jsonl")
        n = {"dev": 24, "test": 192}[split]
        if size == "4" and split == "test":
            n = json.loads((DRAFT / "allocation.json").read_text())["transfer"]
            assert n in (16, 32, 64, 128, 192)
        assert len(rows) == 4 * n
        assert len({r["key"] for r in rows}) == len(rows) // 4
        return [one(19, rows[i : i + 4]) for i in range(0, len(rows), 4)]
    assert paper == 20 and split == "test"
    rows = read(RETRY / f"decisions-{size}.jsonl")
    assert len(rows) == len({r["id"] for r in rows})
    assert all(r["id"] == t["id"] for r in rows for t in r["trials"])
    return [one(20, r["trials"]) for r in rows]


def cost(data):
    ref = sum(t.reference for t in data)
    held = sum(t.common_prefill for t in data)
    actual = sum(t.verified for t in data)
    bad = sum(not t.agreed for t in data)
    return {
        "pairs": len(data),
        "control_ns": ref,
        "verification_ns": actual,
        "mistakes": bad,
        "zero_mistakes_upper_pct": limit(len(data), bad),
        "saved_pct": 100 * (1 - actual / ref) if ref else None,
        "equal_prefill_saved_pct": 100 * (1 - held / ref) if ref else None,
        "mean_ns_saved": (ref - actual) / len(data) if data else None,
    }


def summarize(data):
    assert data
    middle = len(data) // 2
    omit = ceil(len(data) / 20)
    kept = sorted(data, key=lambda t: -abs(t.delta))[omit:]
    yes = [t for t in data if t.accepted]
    no = [t for t in data if not t.accepted]
    hit = cost(yes)["mean_ns_saved"]
    miss = cost(no)["mean_ns_saved"]
    crossing = None
    if yes and no:
        assert isclose(
            (hit * len(yes) + miss * len(no)) / len(data),
            cost(data)["mean_ns_saved"],
            abs_tol=1e-4,
        )
        if hit > 0 and miss < 0:
            crossing = -100 * miss / (hit - miss)
    guards = []
    for gap in GAPS:
        matches = [t for t in data if t.block_gap is not None and t.block_gap >= gap]
        guards.append(
            {
                "min_gap": gap,
                "would_accept": len(matches),
                "different_tokens": sum(not t.draft_agrees for t in matches),
            }
        )
    return {
        "total": cost(data),
        "accepted": cost(yes),
        "fallback": cost(no),
        "accept_pct": 100 * len(yes) / len(data),
        "break_even_accept_pct": crossing,
        "proposal_gaps": guards,
        "trimmed": cost(kept),
        "verifier_first": cost([t for t in data if t.first]),
        "verifier_last": cost([t for t in data if not t.first]),
        "first_half": cost(data[:middle]),
        "second_half": cost(data[middle:]),
    }


def report(paper, size, split="test"):
    out = summarize(get(paper, size, split))
    sums = out["total"]
    if paper == 19:
        old = json.loads((DRAFT / f"timings-{split}-{size}.json").read_bytes())
        pair = old["paired"]["complete-vs-serial"]
        assert sums["pairs"] == old["contexts"]
        assert sums["mistakes"] == old["contexts"] - pair["equal"]
        assert isclose(sums["saved_pct"], pair["total_ns"]["saved_pct"], abs_tol=1e-8)
        for field, method in [
            ("control_ns", "serial"),
            ("verification_ns", "complete"),
        ]:
            assert sums[field] == round(
                old["arms"][method]["totals_ms"]["total_ns"] * 1e6
            )
    else:
        old = json.loads((RETRY / f"results-{size}.json").read_bytes())
        assert sums["pairs"] == old["starts"]
        assert sums["mistakes"] == len(old["agreement"]["differences"])
        for field, method in [
            ("control_ns", "ordinary"),
            ("verification_ns", "verify"),
        ]:
            assert sums[field] == old["main"][method]["total_ns"]
    return out


def models(study):
    if study == 19:
        n = json.loads((DRAFT / "allocation.json").read_text())["transfer"]
        assert n in (0, 16, 32, 64, 128, 192)
        if not n:
            return ("7",)
    return ("7", "4")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study", type=int, choices=[19, 20])
    args = cli.parse_args()
    if not __debug__:
        cli.error("Enable assertions")
    print(
        json.dumps(
            {s: report(args.study, s) for s in models(args.study)}, indent=2, sort_keys=True
        )
    )
