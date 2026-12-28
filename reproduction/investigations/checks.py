"""Exhaustive small controls, plus adversarial and generated tests, all offline."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "study"))
import json, random, itertools, hashlib
from difflib import unified_diff
from functools import lru_cache
import investigation as inv
import placement as pl
import runs, targets, controls, block_tests
from footprint import from_files
from render import payload


def rejects(f, kind=ValueError):
    try:
        f()
    except kind:
        return
    raise AssertionError("expected rejection")


def packing():
    @lru_cache(None)
    def opt(s, c):
        if not s:
            return 0
        best = 1 + opt(s[1:], c)
        for i in range(2, len(s) + 1):
            if None in s[:i] or sum(s[:i]) > c:
                break
            best = min(best, 1 + opt(s[i:], c))
        return best

    count = 0
    for size in range(7):
        for s in itertools.product([None, 0, 1, 2, 5], repeat=size):
            for budget in [0, 1, 3, 6]:
                assert len(runs.pack(s, budget)) == opt(s, budget)
                count += 1
    for bad in [-1, True, "1", 0.0]:
        rejects(lambda: runs.pack([bad], 1))
        rejects(lambda: runs.pack([], bad))
    assert runs.pack([None, 0, 0, 8, 0, 1, 4], 4) == (0, 1, 3, 4, 6)
    return count


def edges():
    count = 0
    for size in range(1, 8):
        for flags in itertools.product(range(4), repeat=size):
            if flags[-1] & 2:
                continue
            seq = [
                runs.Row(bool(k & 1), bool(k & 2), i, 10 + i, i * i, 2) for i, k in enumerate(flags)
            ]
            r, high = runs.score(seq, False)
            active = {i for i, v in enumerate(flags) if v == 3}
            after = {i for i in active if i - 1 in active}
            assert r["eligible"] == len(active) and r["after_first"] == len(after)
            assert r["later_ms"] == sum(10 + i for i in after)
            assert r["later_generated"] == sum(i * i for i in after)
            assert r["runs"] == len(active - after)
            blocks = [len(list(q)) for k, q in itertools.groupby(flags) if k == 3]
            assert max(blocks, default=0) == high
            for n in (2, 3, 4, 8):
                assert r["limit" + str(n)] == sum(sum(j % n != 0 for j in range(b)) for b in blocks)
            count += 1
    rejects(lambda: runs.score([runs.Row(True, True)]))
    rejects(lambda: runs.sight([], []))
    g = [{0, 1}, set(), {2, 4}, {8}]
    assert runs.sight({1, 2}, g) == 3 and runs.suffix({1, 2}, g) == 1
    assert runs.sight({9}, g) == 0 and runs.suffix({9}, g) == 0
    return count


def programs():
    sample = {
        "aa.py": ["one", "two", "def a():", '    return "🌊"', "three"],
        "z.py": ["q", "tWo", "y"],
    }
    visible = {("aa.py", 1), ("z.py", 3)}
    plan = ["other;TWO", "def a|impl;three"]
    shots = 0
    for mode in ("branch", "primary", "plain", "flat", "all", "balanced"):
        for cap in range(120):
            q = inv.query(sample, plan, visible, cap, mode)
            assert q.rows.isdisjoint(visible)
            assert len(q.body.encode()) <= cap
            assert inv.render(sample, q.rows) == q.body
            assert q == inv.query(dict(reversed(list(sample.items()))), plan, visible, cap, mode)
            if mode in ("branch", "balanced"):
                assert q.fallback == 1
            shots += 1
    assert inv.query(sample, ["absent;two"]).body == inv.query(sample, ["two"]).body
    assert inv.query(sample, ["two;three"]).body == inv.query(sample, ["two"]).body
    assert inv.query(sample, ["absent;two"], mode="primary").body == ""
    assert inv.query(sample, ["none"], limit=0).body == ""
    assert controls.automatic(sample, "three missing four three") == ["three"]
    assert not controls.hits(sample, [], visible).rows
    for bad in ["", "|", "x;", "a;b;c", "a||b", "abc\nx", "\x00", "x" * 101]:
        rejects(lambda: inv.query(sample, [bad]))
    for name in ["", "/a", "../a", "a//b", "a/./z", "a\n"]:
        rejects(lambda: inv.query({name: ["text"]}, plan))
    rejects(lambda: inv.query({"a": ["a\rb"]}, plan))
    rejects(lambda: inv.query(sample, plan, limit=65537))
    rejects(lambda: inv.query(sample, plan, mode="invented"))
    return shots


def layouts():
    rng = random.Random(11992)
    tested = 0
    applied = 0
    for _ in range(700):
        vocab = ["", "same", "same", "pen ", "a", "◯", "café", "return"]
        a = tuple(rng.choice(vocab) for _ in range(rng.randrange(1, 30)))
        b = list(a)
        for q in range(rng.randrange(1, 5)):
            i = rng.randrange(len(b) + 1)
            j = rng.randrange(i, min(i + 4, len(b)) + 1)
            b[i:j] = [rng.choice(vocab) for _ in range(rng.randrange(5))]
        b = tuple(b)
        if a == b or not b:
            continue
        before = "".join(z + "\n" for z in a).encode()
        after = "".join(z + "\n" for z in b).encode()
        diff = "".join(
            unified_diff(
                before.decode().splitlines(True), after.decode().splitlines(True), "a/z", "b/z"
            )
        )
        good, minus, around, _, _ = targets.replay(
            {"z": before}, diff, {"z": targets.digest(after)}
        )
        assert good["z"] == after
        target = from_files({"z": before}, good)
        assert target.both() == minus | around
        for known in (dict(enumerate(a)), {i: t for i, t in enumerate(a) if rng.random() < 0.7}):
            fits = target.fits({("z", t + 1) for t in known})
            try:
                edits = pl.normalized(a, b, known)
            except pl.Refused:
                assert not fits
                continue
            assert fits and pl.apply(a, edits) == b
            for rule in ("bare", "three", "grow", "marker"):
                try:
                    data, output, names = pl.compile_patch(
                        {"z": before},
                        {"z": targets.digest(before)},
                        {"z": known},
                        {"z": edits},
                        rule,
                    )
                except pl.Refused:
                    assert rule in ("grow", "marker")
                    continue
                assert data.endswith("*** End Patch") and data.startswith("*** Begin Patch")
                if rule in ("grow", "marker"):
                    assert output["z"] == after
                    applied += 1
        tested += 1
    assert tested > 500 and applied > 1000
    return dict(pairs=tested, guarded=applied)


def headers():
    """Brute force every admissible single-line hint for small words."""
    checked = 0
    for length in range(1, 7):
        for a in itertools.product(("m", "long"), repeat=length):
            for i in range(length):
                for j in range(i + 1, length + 1):
                    for cursor in range(i + 1):
                        for choices in (
                            set(),
                            set(range(cursor, i)),
                            set(range(cursor, i, 2)),
                            set(range(cursor + 1, i, 2)),
                        ):
                            allowed = {a[v] for v in choices}
                            good = []
                            for label in [""] + sorted(allowed):
                                start = a.index(label, cursor) + 1 if label else cursor
                                num = j - i
                                p = next(
                                    q
                                    for q in range(start, length - num + 1)
                                    if a[q : q + num] == a[i:j]
                                )
                                if p == i:
                                    good.append(label)
                            try:
                                answer = pl.marker(a, i, j, cursor, choices)
                            except pl.Refused:
                                assert not good
                            else:
                                assert answer in good and len(answer) == min(map(len, good))
                            checked += 1
    return checked


def invalid():
    before = b"c\nr\nwhatever\nc\nr\n"
    v = hashlib.sha256(before).hexdigest()
    edits = (pl.Edit(4, 5, ("changed",)),)
    known = {4: "r", 2: "whatever"}

    def check(b=before, k=known, ed=edits, m="marker"):
        return pl.compile_patch({"a.txt": b}, {"a.txt": v}, {"a.txt": k}, {"a.txt": ed}, m)

    base, got, _ = check(m="bare")
    assert got["a.txt"] == b"c\nchanged\nwhatever\nc\nr\n"
    assert check(m="three")[1] == got
    assert check()[1]["a.txt"] == b"c\nr\nwhatever\nc\nchanged\n"
    assert "@@ whatever\n" in check()[0]
    rejects(lambda: check(before + b"x\n"))
    rejects(lambda: check(k={4: "r"}))
    rejects(lambda: check(m="grow"))
    rejects(lambda: check(k={4: "wrong", 2: "whatever"}))
    rejects(lambda: check(k={2: "whatever"}))
    rejects(lambda: check(ed=edits * 2))
    rejects(lambda: check(ed=(pl.Edit(4, 5, ("a\n+t",)),)))
    rejects(lambda: check(m="magic"))
    rejects(lambda: pl.rows(b"a\r\n"))
    rejects(lambda: pl.rows(b"no trailing newline"))
    rejects(lambda: targets.replay({"x": b"a\n"}, "bad", {"x": ""}))
    rejects(
        lambda: targets.replay(
            {"x": b"a\n"}, "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n", {"x": "mismatch"}
        )
    )
    shown = {("a.txt", 5): "r"}
    assert payload(shown, [("a.txt", 5, 5, "changed")]) == base
    rejects(lambda: payload(shown, [("../a", 1, 1, "b")]))
    rejects(lambda: payload(shown, [("a.txt", 5, 5, "a")] * 2))
    rejects(lambda: payload(shown, [("a.txt", 3, 3, "b")]), KeyError)


def run():
    assert __debug__
    invalid()
    return dict(
        partitions=packing(),
        streams=edges(),
        packets=programs(),
        headers=headers(),
        diffs=layouts(),
        hunks=block_tests.check(),
    )


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
