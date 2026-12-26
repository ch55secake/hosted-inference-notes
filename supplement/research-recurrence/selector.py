"""A pre-decoding rule and two fixed batch quotas. No file or model access."""

from dataclasses import dataclass
from fractions import Fraction

CAP = 512
CUTOFF = 64
BINS = (64, 128, 256)


@dataclass(frozen=True)
class Prior:
    output: int
    stopped: bool
    changed: bool

    def __post_init__(self):
        assert type(self.output) is int and 1 <= self.output <= CAP
        assert type(self.stopped) is type(self.changed) is bool
        assert self.stopped or self.output == CAP


def first(call, parsed_sha):
    assert len(call["answer_sha"]) == len(parsed_sha) == 64
    assert call["stop"] in ("stop", "length")
    return Prior(
        call["output"], call["stop"] == "stop", call["answer_sha"] != parsed_sha
    )


def gate(p):
    return p.stopped and p.output >= CUTOFF


def cell(p):
    return 2 * sum(p.output >= threshold for threshold in BINS) + int(p.changed)


def fit(pairs):
    """Counts [accepted, eligible] in each of eight historical cells."""
    results = [[0, 0] for _ in range(8)]
    for p, accepted in pairs:
        assert type(accepted) is bool
        if p.stopped:
            slot = results[cell(p)]
            slot[0] += int(accepted)
            slot[1] += 1
    return results


def rate(p, counts):
    if not p.stopped:
        return Fraction(0)
    h, n = counts[cell(p)]
    assert 0 <= h <= n
    return Fraction(h + 1, n + 2)


def quota(priors, scores):
    assert len(priors) == len(scores)
    available = [i for i, p in enumerate(priors) if p.stopped]
    k = min(len(available), len(priors) // 2)
    selected = set(sorted(available, key=lambda i: (-scores[i], i))[:k])
    return [i in selected for i in range(len(priors))]


def freeze(priors, counts):
    rates = [rate(p, counts) for p in priors]
    weighted = quota(priors, [p.output * s for p, s in zip(priors, rates, strict=True)])
    lengths = quota(priors, [p.output for p in priors])
    return [
        [
            p.output,
            int(p.stopped),
            int(p.changed),
            int(gate(p)),
            s.numerator,
            s.denominator,
            int(w),
            int(l),
        ]
        for p, s, w, l in zip(priors, rates, weighted, lengths, strict=True)
    ]
