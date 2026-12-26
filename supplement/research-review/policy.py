"""Review rules. The input selection functions take no expected labels."""

import hashlib
import json
import re
from fractions import Fraction

INTEGER = re.compile(r"[+-]?[0-9]{1,18}")
POLICIES = ("unique", "probe", "all")
BUDGETS = (1, 4, 8)
METHODS = (
    "none",
    "repeat1",
    "repeat4",
    "repeat8",
    "fresh1",
    "fresh4",
    "fresh8",
    "diverse1",
    "longest1",
)


def order(group, text):
    value = json.dumps(
        ["review-20261226", group, text.split()],
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(value.encode()).digest()


def review_indices(group, inputs):
    if len(inputs) < 16 or len({tuple(x.split()) for x in inputs}) != len(inputs):
        raise ValueError("Need at least 16 distinct additional inputs")
    return sorted(range(len(inputs)), key=lambda index: order(group, inputs[index]))[:8]


def features(text):
    nums = [int(v) for v in text.split() if INTEGER.fullmatch(v)]
    if not nums:
        return (0,) * 7
    return (
        len(nums),
        nums.count(0),
        sum(v < 0 for v in nums),
        min(nums),
        max(nums),
        nums[0],
        nums[-1],
    )


def distance(a, b):
    return sum(
        Fraction(abs(x - y), 1 + abs(x) + abs(y)) for x, y in zip(a, b, strict=True)
    )


def diverse(displayed, review):
    if len(displayed) != 4 or len(review) != 8:
        raise ValueError("Expected four displayed and eight review inputs")
    centers = list(map(features, displayed))

    def score(index):
        vector = features(review[index])
        return min(distance(vector, point) for point in centers)

    return max(range(8), key=score)


def longest(review):
    if len(review) != 8:
        raise ValueError("Expected eight review inputs")
    return max(range(8), key=lambda i: len(review[i].split()))


def clean(search):
    return not (search["outer"] or search["aborted"] or search["timeouts"])


def needs(policy, search, probe):
    if policy not in POLICIES:
        raise ValueError("Unknown proposal policy")
    if not search["n"] or not clean(search):
        return False
    if search["n"] == 1 or policy == "all":
        return True
    if policy == "unique":
        return False
    if probe is None:
        raise ValueError("Missing probe")
    return (
        not probe["outer"]
        and not probe["timeouts"]
        and probe["n"] == search["n"]
        and probe["probes"] > 0
        and probe["classes"] == 1
    )


def proposed(policy, row):
    if not needs(policy, row["search"], row["probe"]):
        return False
    c = row["confirm"]
    return bool(c["green"] and c["same"])


def order_of_checks():
    for i in range(8):
        kinds = ("repeat", "fresh") if i % 2 == 0 else ("fresh", "repeat")
        for name in kinds:
            yield name, i


def plan(method, indices):
    if method not in METHODS:
        raise ValueError("Unknown review method")
    if method == "none":
        return []
    if method in ("diverse1", "longest1"):
        j = indices[method[:-1]]
        if type(j) is not int or not 0 <= j < 8:
            raise ValueError("Review index out of range")
        return [("fresh", j)]
    return [(method[:-1], j) for j in range(int(method[-1]))]


def decide(method, indices, checks):
    """Return acceptance, reached worker count, and measured worker time."""
    elapsed = 0
    count = 0
    for kind, j in plan(method, indices):
        item = checks[kind][j]
        count += 1
        elapsed += item["wall_us"]
        if not item["green"] or not item["same"]:
            return False, count, elapsed
    return True, count, elapsed
