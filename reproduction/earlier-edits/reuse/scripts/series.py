"""Balanced schedule of four equivalent ways to deliver one verification result."""

import sys
from itertools import permutations, product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from base import FORMS, LIBS

ARMS = ("fresh_final", "fresh_early", "ready_final", "ready_early")
SETTINGS = tuple(product(FORMS, LIBS))
CASES = (("direct", 500), ("direct", 100), ("direct", 0), ("reverse", 500))
CONTROL = ("diagnostic", "dependent", "rescue", "drift", "rejected")


def orders(r):
    return tuple((j + r) % 4 for j in (0, 1, 3, 2))


def plan():
    for b in range(12):
        for profile in orders(b):
            form, lib = SETTINGS[profile]
            for setting in orders(b + profile):
                case, gap = CASES[setting]
                if b >= 4 and setting:
                    continue
                for place, idx in enumerate(orders(b + profile + setting)):
                    yield form, lib, case, gap, b, place, ARMS[idx]
    for j, (form, lib) in enumerate(SETTINGS):
        for k, case in enumerate(CONTROL):
            for pos, arm in enumerate(ARMS[2:][:: (-1 if (k + j) % 2 else 1)]):
                yield form, lib, case, 100, 0, pos, arm


def bench():
    below = list(permutations(("fresh", "empty", "ready")))
    for b in range(12):
        for j in orders(b):
            form, lib = SETTINGS[j]
            yield form, lib, b, below[(b + j) % 6]
