"""Exhaustively check the conversion from a signed edit to anchored replacements."""

from itertools import product

from placement import Refused, apply
from runblocks import anchored, changes


def check():
    cases = supported = 0
    for n in range(1, 7):
        for signs in product((" ", "+", "-"), repeat=n):
            hunk = tuple((s, str(i % 3)) for i, s in enumerate(signs))
            a = tuple(t for s, t in hunk if s != "+")
            b = tuple(t for s, t in hunk if s != "-")
            for parts in (
                [(0, hunk)],
                [(sum(t != "+" for t in signs[:i]), (x,)) for i, x in enumerate(hunk)],
            ):
                runs = tuple(changes(a, parts))
                for mask in range(1 << len(a)):
                    known = {i for i in range(len(a)) if mask & (1 << i)}
                    fits = bool(runs) and all(
                        set(range(i, j)) <= known if i < j else bool({i - 1, i} & known)
                        for i, j, _ in runs
                    )
                    cases += 1
                    try:
                        ops = anchored(a, runs, known)
                    except Refused:
                        assert not fits
                    else:
                        assert fits and apply(a, ops) == b
                        assert all(set(range(t.start, t.stop)) <= known for t in ops)
                        supported += 1
    return cases, supported


if __name__ == "__main__":
    print(check())
