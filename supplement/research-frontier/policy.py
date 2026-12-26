"""Sequential comparison with up to two independent attempts on a fresh copy."""

from dataclasses import dataclass
from itertools import product
from math import isclose


def run(plan, launch, passes):
    """Caller supplies isolated runner and a trustworthy, local boolean gate.

    The callback receives just a system name. Keep an unsuccessful draft
    private and never dispatch changes to an external repository here.
    """
    if not 1 <= len(plan) <= 2:
        raise ValueError("Expect one or two systems")
    for i, system in enumerate(plan, 1):
        draft = launch(system)
        ok = passes(draft)
        if type(ok) is not bool:
            raise ValueError("Require a binary check")
        if ok:
            return draft, i
    return None, len(plan)


@dataclass(frozen=True)
class Attempt:
    passed: int
    spend: int | None  # nanodollars
    execution: int | None  # microseconds
    whole: int | None
    output: int
    cheap: int | None = None
    short: int | None = None
    long: int | None = None

    def __post_init__(self):
        assert self.passed in (0, 1)
        assert all(
            v is None or (type(v) is int and v >= 0) for v in self.__dict__.values()
        )


SCALE = {
    "spend": 10**9,
    "execution": 10**6,
    "whole": 10**6,
    "output": 1,
    "cheap": 10**9,
    "short": 10**9,
    "long": 10**9,
}


def mean(a):
    return sum(a) / len(a)


def charge(a, b):
    return None if a is None or b is None else a + b


def rows(first, second=None, same=False, indexed=False):
    if second is None:
        return [(x, None) for x in first]
    if indexed:
        assert not same and len(first) == len(second)
        return list(zip(first, second, strict=True))
    return [
        (a, b)
        for i, a in enumerate(first)
        for j, b in enumerate(second)
        if not same or i != j
    ]


def task(first, second=None, *, same=False, indexed=False):
    """Expected values over ordered indices. Never drop a failed trial."""
    pairs = rows(first, second, same, indexed)
    observed = []
    for a, b in pairs:
        reached = b is not None and not a.passed
        win = a.passed or (b.passed if reached else 0)
        obs = {"wins": int(win), "attempts": 1 + int(reached)}
        for key in SCALE:
            obs[key] = charge(getattr(a, key), getattr(b, key) if reached else 0)
        observed.append(obs)
    if not observed:
        raise ValueError("No possible pair")
    out = {}
    for k in observed[0]:
        vals = [o[k] for o in observed]
        out[k] = None if None in vals else mean(vals) / SCALE.get(k, 1)
    return out


def average(rows):
    return {
        k: None if any(r[k] is None for r in rows) else mean([r[k] for r in rows])
        for k in rows[0]
    }


def all_orders(groups):
    methods = list(groups)
    out = {m: task(groups[m]) for m in methods if groups[m]}
    for a, b in product(methods, repeat=2):
        x, y = groups[a], groups[b]
        if not x or not y or (a == b and len(x) < 2):
            continue
        out[a + b] = task(x, y, same=a == b)
        # Alternative count: omit one second draw for each own failed first.
        fails = sum(1 - t.passed for t in x)
        denom = len(x) * (len(y) - int(a == b))
        cross = out[a + b]
        assert isclose(
            cross["wins"], out[a]["wins"] + fails * sum(r.passed for r in y) / denom
        )
        assert isclose(cross["attempts"], 1 + fails / len(x))
        for k, scale in SCALE.items():
            if cross[k] is None or out[b][k] is None:
                continue
            repeat_charge = (
                sum(getattr(t, k) for t in y if not t.passed) if a == b else 0
            )
            increment = (fails * sum(getattr(t, k) for t in y) - repeat_charge) / denom
            assert isclose(cross[k], out[a][k] + increment / scale)
    return out


def minimum_margin(group, discount, cap):
    """Minimum (1-discount) OS spend less SO spend, missing slots free to vary.

    group only contains corroborated trials. Each system has five slots.
    Each unconfirmed slot can have arbitrary price in [0,cap] and grade in
    {0,1}. Crucially, observed trial costs are never clipped.
    """
    assert 0 <= discount <= 1 and cap >= 0
    s, o = (group[k] for k in "SO")
    assert 0 <= len(s) <= 5 and 0 <= len(o) <= 5
    ps = sum(a.passed for a in s) / 5
    po = (sum(a.passed for a in o) + 5 - len(o)) / 5
    cost_s = (sum(a.spend for a in s) / 1e9 + (5 - len(s)) * cap) / 5
    cost_o = (sum(a.spend for a in o) / 1e9 + (5 - len(o)) * cap * (ps < discount)) / 5
    return (ps - discount) * cost_o - (po + discount * (1 - po)) * cost_s


def cap_bound(groups, discount):
    def margin_at(cap):
        return mean([minimum_margin(g, discount, cap) for g in groups])

    start = margin_at(0)
    loss = start - margin_at(1)
    assert loss >= -1e-12
    if start < 0:
        threshold = None
    elif loss <= 1e-12:
        threshold = "unbounded"
    else:
        threshold = start / loss
        assert abs(margin_at(threshold)) < 1e-8
    return {
        "margin_at_zero": start,
        "loss_per_dollar": loss,
        "weak_cap_threshold": threshold,
        "margin_by_cap": {str(c): margin_at(c) for c in (25, 50, 100, 200)},
    }
