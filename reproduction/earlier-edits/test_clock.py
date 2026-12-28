"""Exhaustive small clocks and independent decision accounting."""

import sys
from dataclasses import replace
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "core"))
from broader import larger
from recipient import Choice, count
from schedule import Run, Step, Window, joint, merge, opportunity, search, tally


def replay(clock, h, p, w, x, d):
    # Independent absolute-time execution. Preserve the rest of the reply.
    before = h + p + w
    critical = max([before + clock.stream] + [before + op.end for op in clock.runs])
    residue = before + clock.end - critical
    v = before - x
    finishes = [v + clock.stream]
    for op in clock.runs:
        start = v + op.begin
        if op.movable:
            start = min(start, d)
        finishes.append(start + op.end - op.begin)
    return before + clock.end - (max(finishes) + residue)


def clocks():
    n = m = 0
    for stream in range(3):
        choices = [
            Run(b, c, q)
            for b in range(stream + 1)
            for c in range(b, 5)
            for q in [True, False]
        ]
        for a, b in product(choices, repeat=2):
            if not (a.movable or b.movable):
                continue
            v = Window(stream, 7, (a, b))
            for h, p, w in product(range(4), range(3), range(2)):
                n += 1
                z = opportunity(v, h, p, w)
                for d in range(p + w + 1):
                    prev = None
                    for x in range(h + 1):
                        m += 1
                        result = joint(v, h, p, w, x, d)
                        assert result == replay(v, h, p, w, x, d)
                        if prev is not None:
                            assert result in (prev, prev + 1)
                        prev = result
                for field, x, d in [
                    ("at_call", 0, h + p + w),
                    ("post", 0, h + p),
                    ("concurrent", 0, p),
                    ("instant", 0, 0),
                    ("advance", h, p),
                    ("fast", h, 0),
                ]:
                    assert z[field] == replay(v, h, p, w, x, d)
                assert z["advance"] == z["concurrent"] + h - z["double_count"]
                assert z["tail"] <= max(q.end - q.begin for q in v.runs if q.movable)
    for inp in [
        (3, 2, (Run(2, 2, True),)),
        (3, 4, (Run(2, 2, False),)),
        (3, 4, (Run(4, 4, True),)),
        (2, 3, ()),
    ]:
        try:
            Window(*inp)
        except ValueError:
            continue
        raise AssertionError("invalid clock accepted")
    return n, m


def step(name="read", **kw):
    x = Step(True, True, True, (name,), (name,), 12, 6, 8, True, True, True, 0, None)
    return replace(x, **kw)


def cases():
    L = step()
    P = step("patch", same=False)
    V = step(
        "shell",
        narrow=("check",),
        foreground=1,
        window=Window(2, 12, (Run(1, 11, True),)),
    )
    K = step("shell", narrow=("observe",))
    R = step("read", silent=False)
    X = step("other")
    F = step("read", success=False)
    Z = replace(P, adjacent=False)
    for seq, expect in [
        ([L, L, P, V], 1),
        ([L, L, L, P], 2),
        ([L, R, P], 0),
        ([L, L, F, P], 0),
        ([L, L, Z], 0),
        ([L, L, K, P], 0),
        ([L, L, P, L, L, P], 2),
        ([L, L, X, L, L, P], 1),
    ]:
        z = tally(seq)
        assert z["native"]["n"] == expect
        assert z["native"]["ms"] == expect * 12
    seq = [L, L, P, V]
    a = tally(seq)
    assert (
        a["native"]["advance"] == 13
        and a["native"]["concurrent"] == 9
        and a["native"]["fast"] == 21
    )
    assert a["native"]["double_count"] == 8 and a["native"]["loose"] == 21
    seq = [L, L, P, L, K, V]
    z = tally(seq)
    assert z["stable"]["post"] == 9 and not z["immediate"]["windows"]
    assert z["native"]["loose"] == 21
    assert list(search([P, K, replace(V, connected=False)], 0)) == [(2, False)]
    assert not list(search([P, X, V], 0))
    assert not list(search([P, L, replace(V, adjacent=False)], 0))
    assert tally([P, replace(V, window=None)])["all_checks"]["allowance"] == 12
    assert tally([P, replace(V, same=False)])["stable"]["windows"] == 0
    assert tally([P, replace(V, same=False)])["immediate"]["windows"] == 1
    r = tally([P, L, V, P])
    assert r["any_shell"]["overlap_tail"] == 9 and r["any_shell"]["loose"] == 12
    r = merge([(0, z), (1, a)])
    assert r["native"]["advance"] == 34 and r["all_checks"]["max_tail"] == 9
    seq = [L, L, K, X, L, P, L, F, L, P]
    z = larger(seq, ["source"] * len(seq))
    assert z["syntax"]["n"] == 0 and z["spaced"]["n"] == 4
    n = 0
    for i in range(1, 7):
        for pattern in product("rpe", repeat=i):
            q = [
                Choice(
                    True,
                    j < i - 1,
                    t == "r",
                    t == "p",
                    t == "p",
                    False,
                    t == "p",
                    1,
                    j + 1,
                    j * 3,
                    j * 4,
                )
                for j, t in enumerate(pattern)
            ]
            z = count(q)
            expected = set()
            for j, c in enumerate(pattern):
                if c != "p":
                    continue
                k = j - 1
                while k >= 1 and pattern[k] == pattern[k - 1] == "r":
                    expected.add(k)
                    k -= 1
            assert z["edit_n"] == len(expected)
            assert z["edit_out"] == sum(j + 1 for j in expected)
            assert z["suffix"] == sum(
                pattern[j - 1] == pattern[j] == "r" for j in range(1, i - 1)
            )
            n += 1
    return n


def test():
    v, w = clocks()
    return {"schedules": v, "interior_choices": w, "recipient_sequences": cases()}


if __name__ == "__main__":
    print(test())
