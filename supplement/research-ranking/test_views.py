"""Hand-calculated indexing and decision checks. Pure standard library."""

import unittest

from estimate import outcome, stats
from verify_ranks import verify_cell
from views import WORDS, build, digest, fill, lexical, parse, subset, top

NAMES = WORDS[:6]
TOKENS = dict(zip(NAMES, [10, 11, 20, 8, 16, 17]))
NS = [2, 4, 10, 11, 17, 19]


def example(mode):
    case = {
        "key": "demo",
        "full": NS,
        "tags": NAMES,
        "best": [4, 19, 17, 10, 11, 2],
        "arms": {mode: {"input": 100}},
    }
    r = {
        "key": "demo",
        "mode": mode,
        "input": 100,
        "output": 1,
        "stop": "length",
        "values": [-12, -9, -11, -10, -8, -8],
        "lexicon": [100, 16, 17, 11, 8] + list(range(21, 36)),
        "first": 100,
        "picked": [17, 19, 4, 11, 10],
        "ms": 12,
        "generation_ms": 11,
        "answer": "?",
        "answer_sha": digest("?"),
        "strict": None,
    }
    return case, r


class TestViews(unittest.TestCase):
    def test_intervals(self):
        src = "def f():\n\n    return 1\n# note\n"
        task = {"source": src, "question": "Which value?", "path": "abc.py"}
        frame = build(task, "full-list")
        self.assertEqual(frame.numbers, (1, 3, 4))
        self.assertEqual(frame.labels, ("AA", "AC", "AD"))
        self.assertIn("AA\tdef f():\n...\t[omitted]\nAC\t    return 1\n", frame.text)
        self.assertEqual(build(task, "short-scores").labels, frame.labels)
        with self.assertRaises(ValueError):
            build(task, "missing")

    def test_shortlist(self):
        rows = {i: "test" if i != 99 else "needle" for i in range(1, 101)}
        ordered = lexical("needle", rows)
        self.assertEqual(ordered[:2], [99, 1])
        self.assertEqual(subset(rows, ordered), list(range(1, 25)) + [98, 99, 100])
        self.assertEqual(subset(NS, [4, 10]), [4, 10, 11])
        self.assertEqual(fill([4, 11], NS), [4, 11, 2, 10, 17])

    def test_parse(self):
        self.assertEqual(parse("AE AA AD AB AF", NAMES), ([4, 0, 3, 1, 5], True))
        self.assertEqual(parse("AA. AC AA AC AF", NAMES), ([0, 2, 5], False))
        self.assertEqual(parse("xAA ŁAC! AB4 _AC 1AD AF", NAMES), ([5], False))
        self.assertEqual(parse("??", NAMES), ([], False))
        self.assertEqual(parse("AA AB AC AD AE AF", NAMES), ([0, 1, 2, 3, 4], False))
        self.assertEqual(parse("AA AB AC AD AD", NAMES), ([0, 1, 2, 3], False))

    def test_score(self):
        self.assertEqual(top([-5, -1, -1], [9, 3, 1]), [2, 1, 0])
        with self.assertRaises(ValueError):
            top([float("nan")], [1])
        with self.assertRaises(ValueError):
            top([1], [1, 2])

    def test_rank(self):
        mode = "full-scores"
        case, r = example(mode)
        out, variants, flags = verify_cell(case, mode, r, TOKENS, True)
        self.assertFalse(flags["valid_first"])
        self.assertEqual(variants["chosen"], [17, 19, 4, 11, 10])
        self.assertEqual(variants["top20"], [17, 19, 4, 11])
        self.assertEqual(variants["top20_fill"], [17, 19, 4, 11, 10])
        self.assertEqual(verify_cell(case, mode, out, TOKENS)[1], variants)
        r["lexicon"][1] = 22
        with self.assertRaises(AssertionError):
            verify_cell(case, mode, r, TOKENS, True)

    def test_list(self):
        mode = "full-list"
        case, r = example(mode)
        reply = "I think AA ... AB, AB."
        r.update(
            stop="stop",
            output=12,
            answer=reply,
            answer_sha=digest(reply),
            picked=[2, 4],
            strict=False,
        )
        out, variants, flags = verify_cell(case, mode, r, TOKENS, True)
        self.assertNotIn("answer", out)
        self.assertEqual(variants["chosen"], [2, 4])
        self.assertEqual(variants["filled"], [2, 4, 19, 17, 10])
        self.assertEqual(variants["strict"], [])
        self.assertFalse(flags["five"])
        self.assertEqual(verify_cell(case, mode, out, TOKENS)[1], variants)

    def test_cost(self):
        r = {
            "gold": {5},
            "lexical": [1, 2, 3, 4, 5],
            "arms": {
                "short-scores": {
                    "input": 96,
                    "output": 1,
                    "ms": 7.5,
                    "predictions": {"chosen": [7, 5, 6, 4, 1]},
                }
            },
        }
        self.assertEqual(outcome(r, "short-scores"), (1, 100, 75000, 0, 96, 1))
        self.assertEqual(outcome(r, "bm25"), (1, 0, 0, 0, 0, 0))
        self.assertEqual(stats([10, 5, 4, 100, 200, 50, 100]), (10.0, 60.0, 50.0))
        self.assertEqual(stats([10, 5, 0, 80, 0, 50, 0]), (50.0, None, None))


if __name__ == "__main__":
    unittest.main()
