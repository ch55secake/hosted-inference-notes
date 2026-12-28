import itertools
import random
import sys
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "flow")]
import audit
from cycles import measure, pool
from progress import receipt, repeat, reversals
from reader import Result, Run, Step, build, runs
from versions import tally

from example_session import event, notice, sample, tool


def brute(rows, clean):
    whole, any_patch = set(), set()
    for i, x in enumerate(rows):
        if not x.changed():
            continue
        prev = x.start
        for j in range(i, len(rows)):
            q = rows[j]
            if (
                q.start != prev
                or not q.start
                or not q.end
                or (clean and (not q.ok or q.edit != q.changed()))
            ):
                break
            if q.end == x.start and q.changed():
                whole.update(range(i, j + 1))
                if any(z.edit for z in rows[i : j + 1]):
                    any_patch.update(range(i, j + 1))
            prev = q.end
    return whole, any_patch


class Reversals(unittest.TestCase):
    def test_finite_versions(self):
        for path in itertools.product("abc", repeat=5):
            for flags in itertools.product([True, False], repeat=4):
                rows = tuple(
                    Step(start=a, end=b, edit=y)
                    for a, b, y in zip(path, path[1:], flags)
                )
                for clean in (False, True):
                    self.assertEqual(reversals(rows, clean), brute(rows, clean))

    def test_discontinuities(self):
        rng = random.Random(782)
        for _ in range(1000):
            last = "a"
            rows = []
            for _ in range(rng.randrange(15)):
                a, b = (
                    rng.choice([last, last, last, None, "b"]),
                    rng.choice(["a", "b", "c", None]),
                )
                last = b
                rows.append(
                    Step(
                        start=a,
                        end=b,
                        edit=rng.choice([True, False]),
                        ok=rng.random() > 0.2,
                    )
                )
            for clean in (False, True):
                self.assertEqual(reversals(rows, clean), brute(rows, clean))

    def test_every_tool_in_an_earlier_decision(self):
        x = Step(start="a", end="a", tools=2)
        one = receipt(tool("read", body="a page"))
        two = receipt(tool("read", body="a second page"))
        pairs = [(one, one), (one, two), (one, two), (one, None), (one, two)]
        sets, c = repeat([x] * 4 + [replace(x, start="b", end="b")], pairs)
        self.assertEqual(sets["stable"], {2})
        self.assertEqual(sets["exact"], {2, 4})
        self.assertEqual(c["exact"], 6)
        self.assertFalse(receipt(tool("shell", code=True, body="x")))
        self.assertFalse(receipt(tool("shell", code=1, body="x")))

    def test_coordinate(self):
        d = audit.rows(
            "@@ -2,2 +2,2 @@\n line of context\n-return before + 1\n+return before + 2\n"
        )
        self.assertEqual({i for i, s in audit.additions(d)}, {3})
        self.assertIsNone(audit.rows("@@ -1 +1 @@\n-only the old line\n"))
        self.assertFalse(
            audit.additions(
                audit.rows(
                    "@@ -1 +1 @@\n-keep the same variable\n+  keep the same variable\n"
                )
            )
        )
        self.assertEqual(audit.location("/a/b/../bad/x", "/a/b"), "outside")
        self.assertEqual(audit.location("p.py", "/other"), "relative")
        patch = event(0, "a", "a", tool("patch"))
        item = tool(
            "read",
            body="Read file /demo/price.py, lines 4 to 4\n4: return subtotal + 2",
        )
        read = event(1, "a", "a", item)

        def matches(seq):
            return audit.analyze("/other", seq)[0]["flat"]["later_decisions"]

        self.assertEqual(matches([patch, read, read]), 1)
        self.assertEqual(matches([patch, dict(kind="break"), read]), 0)
        self.assertEqual(matches([patch, event(1, "a", "b", tool("patch")), read]), 0)
        item["state"]["content"][0]["text"] = item["state"]["content"][0][
            "text"
        ].replace("4:", "5:")
        self.assertEqual(matches([patch, read]), 0)


class Cycles(unittest.TestCase):
    def test_async_crossing(self):
        a = list(sample())
        run = build(a, True)
        c, z = tally(run, "exact")
        self.assertEqual(c["strong"], 1)
        self.assertEqual(z["react"], {4})
        a[6] = event(5, "a", "a", tool("shell", key="next"))
        a[7:7] = [event(6, "a", "d", tool("patch")), notice("next", 0)]
        c, z = tally(build(a, True), "exact")
        self.assertEqual(c["strong"], 0)
        self.assertEqual(c["last_cross"], 1)
        self.assertEqual(c["last_fixed"], 0)
        self.assertEqual(z["retrieved"], {2, 3, 4})

    def test_alternate_matcher(self):
        rng = random.Random(826)
        for _ in range(1100):
            n = rng.randrange(1, 16)
            steps = tuple(Step(edit=rng.random() < 0.3) for i in range(n))
            v = []
            for i in range(n):
                for j in range(rng.randrange(4)):
                    v.append(
                        Result(
                            i,
                            rng.randrange(i + 1, n + 1),
                            rng.choice([b"a", b"b"]),
                            b"d",
                            True,
                            True,
                            rng.randrange(2),
                        )
                    )
            rng.shuffle(v)
            for kind in ("exact", "command"):
                tally(Run(steps, tuple(v), Counter()), kind)

    def test_notices(self):
        d = pool([("g", sample())], True)
        self.assertEqual(d["exact_closed"]["n"], 3)
        self.assertEqual(d["exact_after"]["n"], 1)
        self.assertEqual(d["exact_regression"]["n"], 3)
        self.assertEqual(d["scope"]["n"], 7)
        self.assertEqual(d["exact_closed"]["generated"], 30)
        self.assertEqual(pool([("g", sample())])["exact"]["closed"], 0)
        x = list(sample())
        x[4], x[5] = x[5], x[4]
        self.assertEqual(pool([("g", x)], True)["exact"]["closed"], 0)
        x = list(sample())
        x[4] = notice("unknown")
        self.assertEqual(pool([("g", x)], True)["audit"]["unresolved_notice"], 1)
        with self.assertRaises(ValueError):
            build([x[2], x[2]], True)

    def test_exit_and_input(self):
        x = list(sample())
        x[6]["parts"][0]["state"]["input"]["description"] = "re-run"
        d = pool([("g", x)], True)
        self.assertEqual((d["exact"]["closed"], d["command"]["closed"]), (0, 1))
        x[6]["parts"][0]["state"]["metadata"]["exit"] = False
        self.assertEqual(pool([("g", x)], True)["command"]["closed"], 0)
        self.assertEqual(len(list(runs([*sample(), *sample()], True))), 2)

    def test_overlapping_failures_and_mixed_success(self):
        rows = tuple(Step(edit=i in {0, 2, 4}, tools=1) for i in range(8))
        ret = tuple(
            Result(i, i + 1, b"x", b"y", True, True, z)
            for i, z in ((1, 1), (3, 2), (5, 1), (5, 0), (7, 0))
        )
        sig, c = measure(Run(rows, ret, Counter()), "exact")
        self.assertEqual(sig["closed"], set(range(1, 7)))
        self.assertEqual(c["closed"], 2)
        self.assertEqual(c["repeat_fix"], 1)
        self.assertEqual(c["no_edit"], 1)
        self.assertEqual(sig["after"], set(range(2, 7)))

    def test_finite_windows(self):
        # A fresh calculation at each position counts the union without interval mutation.
        for seq in itertools.product("efp_", repeat=6):
            rows = tuple(Step(edit=s == "e", tools=1) for s in seq)
            ret = tuple(
                Result(i, i + 1, b"a", b"a", True, True, int(s == "f"))
                for i, s in enumerate(seq)
                if s in "fp"
            )
            z, c = measure(Run(rows, ret, Counter()), "exact")
            windows = []
            for i, s in enumerate(seq):
                if s != "f" or "e" not in seq[:i] or "p" not in seq[i + 1 :]:
                    continue
                end = seq.index("p", i + 1)
                if "e" in seq[i + 1 : end]:
                    windows.append((i, end))
            self.assertEqual(c["closed"], len(windows))
            self.assertEqual(
                z["closed"],
                {j for j in range(6) if any(a <= j < b for a, b in windows)},
            )


if __name__ == "__main__":
    unittest.main()
