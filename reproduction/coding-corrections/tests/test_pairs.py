import itertools
import json
import statistics
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "public"))
from landmark import Mark, moments, simulate, tagged, windows
from paired import Attempt
from signals import check, flags
from split import PRIOR, Slot, ledger, pair, slices


def enumerate_assignments(groups, kind):
    # Exhaust every labelled slot combination, including repeated issue labels.
    selected = []
    for side in zip(*groups):
        n = sum(r.hits for r in side)
        slots = [
            idx for idx, x in enumerate(side) for _ in range(x.opportunities(kind))
        ]
        selected.append([set(r) for r in itertools.combinations(slots, n)])
    k = []
    d = []
    for a, b in itertools.product(*selected):
        k.append(len(a | b))
        d.append(
            sum(x.length - y.length for i, (x, y) in enumerate(groups) if i in a | b)
        )
    return {
        name: (statistics.mean(v), statistics.pvariance(v))
        for name, v in (("pairs", k), ("gap", d))
    }


class Pairs(unittest.TestCase):
    def test_finite_permutations(self):
        for n, m in itertools.product(range(3), repeat=2):
            groups = [
                (Mark(3, 2, n, 0), Mark(1, 1, 0, 1)),
                (Mark(2, 1, 0, 2), Mark(4, 2, m, 0)),
                (Mark(1, 0, 0, 1), Mark(1, 0, 0, 1)),
            ]
            for kind in ("check", "all"):
                expect = enumerate_assignments(groups, kind)
                seen = moments(groups, kind)
                for k, v in expect.items():
                    for a, b in zip(v, seen[k], strict=True):
                        self.assertAlmostEqual(a, b, places=10)
        self.assertEqual(simulate(groups, "check", 16), simulate(groups, "check", 16))

    def test_landmarks(self):
        yes = Slot("check", "x", test=True, red=True, success=True)
        no = Slot("other")
        a = tagged([no, no, yes, no, no, yes])
        b = tagged([no, no, no])
        self.assertEqual(a.tail, 3)
        self.assertEqual(b.tail, 0)
        x = windows([(a, b), (b, b)])
        self.assertEqual(x["all"]["gap"], 3)
        self.assertEqual(x["marked"]["tail"], 3)
        self.assertEqual(x["all"]["before"], 0)
        self.assertEqual(x["early"]["n"], 1)
        self.assertNotIn("common_tag", x)

    def test_nonexclusive(self):
        w = Slot("write", success=True)
        e = Slot("check", "a", test=True, nz=True)
        t = Slot("check", "b", test=True, success=True)
        u = Slot("check", "a", test=True, success=True, green=True)
        r = Slot("check", "a", test=True, success=True, red=True, hidden=True)
        end = Slot("last")
        z = slices([e, w, e, r, w, t, u, end], 1)
        self.assertEqual(z["any_test_failure"], {2, 3})
        self.assertEqual(z["exact"], {2, 3, 4, 5})
        self.assertEqual(z["summary"], {3, 4, 5})
        self.assertEqual(z["loose"], {2, 3, 4})
        self.assertEqual(z["exact_exit"], {2, 3, 4, 5})
        self.assertFalse(slices([w, e, u, w, u, end], 0)["exact"])
        self.assertEqual(ledger([w, r, end], 0)["hidden"], 1)

    def test_tied_and_retimed(self):
        def trial(i, n):
            return Attempt(
                "project",
                "ok",
                "ask",
                "one",
                1,
                dict(calls=n, out=20, ms=50, input=100, uncached=70),
                dict(probable=i),
            )

        q = Slot("look", success=True)
        w = Slot("write", success=True)
        p = Slot("write", success=True, match=True)
        e = Slot("last")
        t = [trial(0, 5), trial(1, 4)]
        rows = [[w, q, q, p, e], [q, p, q, e]]
        _, d = pair(t, rows, ((0, 1), {}))
        self.assertEqual((d["before"], d["after"], d["total"]), (1, 2, 1))
        self.assertEqual((d["lag"], d["retimed"], d["reversed"]), (3, -1, 1))
        self.assertIsNone(pair([t[0], t[0]], rows, ((0, 1), {})))

    def test_independent_reference(self):
        ref = json.loads((PRIOR / "outcomes/paired.json").read_bytes())
        land = json.loads((ROOT / "results/landmark.json").read_bytes())
        for fold in ("dev", "test"):
            d = json.loads((ROOT / "results" / f"long-{fold}.json").read_bytes())
            for arm, x in d.items():
                for label, y in x["panels"].items():
                    z = ref[fold][arm][label]["counts"]
                    self.assertEqual(y["before"], z["pre_gap"])
                    self.assertEqual(y["total"], z["a_calls"] - z["b_calls"])
                    self.assertEqual(y["after"], z["a_rest"] - z["b_rest"])
                    self.assertEqual(
                        sum(v for k, v in y.items() if k.startswith("delta_")),
                        y["after"],
                    )
                    self.assertEqual(y["aligned"] + y["common"], y["after"])
                    self.assertEqual(y["increase"] - y["decrease"], y["after"])
                    if fold == "test" and label in land[arm]:
                        q = land[arm][label]["counts"]
                        self.assertEqual(y["after"], q["all"]["gap"])
                        self.assertEqual(
                            q["all"]["gap"], q["all"]["tail"] + q["all"]["before"]
                        )
                        self.assertEqual(
                            q["all"]["gap"],
                            sum(
                                q.get(k, {}).get("gap", 0)
                                for k in ("both", "neither", "early", "late")
                            ),
                        )
                        self.assertEqual(
                            y["without_any_test_failure_gap"], q["neither"]["gap"]
                        )
                        self.assertEqual(y["a_post"] - y["pairs"], q["all"]["early"])

    def test_diagnostics(self):
        self.assertTrue(check("cd app && uv run pytest -q | tail"))
        self.assertFalse(check("cat test.py"))
        self.assertEqual(flags("\x1b[31m2 failed\x1b[0m\n1 passed"), (True, True))
        self.assertEqual(flags("An old receipt had 3 failed checks"), (False, False))
        self.assertFalse(flags("x" * 262144 + "\n2 failed")[0])


if __name__ == "__main__":
    unittest.main()
