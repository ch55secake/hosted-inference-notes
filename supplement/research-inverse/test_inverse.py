"""Offline, synthetic regression tests. No archive, model or tokenizer needed."""

import json
import unittest
from collections import Counter
from random import Random

import audit
from decoder import (
    CLOSE,
    EDITOR,
    HEADER,
    MAIN,
    NEW,
    OPEN,
    Display,
    corpus,
    observation,
    parse,
    predict,
    retrieve,
    stitch,
)
from extension import rows_by_policy
from measure import common, number
from score import Event, outcome, prices, verify


def call(**args):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {"id": "A", "function": {"name": EDITOR, "arguments": json.dumps(args)}}
        ],
    }


def tool(text):
    return {"role": "tool", "name": EDITOR, "tool_call_id": "A", "content": text}


def rows(*values, start=1):
    return "".join(f"{n:6d}\t{line}\n" for n, line in enumerate(values, start))


class Prefix(unittest.TestCase):
    def test_empty_and_trailing_lf(self):
        stub = "some text\n" + OPEN + "path" + CLOSE + NEW
        self.assertEqual(parse(stub + CLOSE), ("path", ""))
        self.assertEqual(parse(stub + "x\n" + CLOSE), ("path", "x\n"))
        self.assertIsNone(parse(stub + "x" + CLOSE[:-1]))

    def test_reject_wrong_shape(self):
        for prefix in (
            OPEN + "a\nb" + CLOSE + NEW + "x",
            OPEN + CLOSE + NEW + "x",
            OPEN + "a" + CLOSE + "<parameter=old_str>\nx",
            OPEN + "a" + CLOSE + NEW + "x" + CLOSE + "additional",
        ):
            self.assertIsNone(parse(prefix + CLOSE))


class Memory(unittest.TestCase):
    def setUp(self):
        self.request = call(command="view", path="source")
        self.header = HEADER + "source:\n"

    def test_rows_keep_whitespace_and_empty(self):
        text = self.header + rows("\tleft  ", "", "right", start=73)
        display = observation(self.request, tool(text))
        self.assertEqual(display, Display("source", "view", "\tleft  \n\nright", 73))

    def test_stop_at_bad_rows(self):
        for edge in (
            "     3\tb\n",
            "2\tb\n",
            "     2 b\n",
            "     2\t<response clipped>\n",
            "     2\tb",
        ):
            text = self.header + rows("a") + edge
            self.assertEqual(observation(self.request, tool(text)).text, "a")

    def test_require_paired_call(self):
        result = tool(self.header + rows("body"))
        self.assertIsNone(observation(self.request, dict(result, tool_call_id="B")))
        self.assertIsNone(observation(self.request, dict(result, name="other")))
        self.assertIsNone(observation(self.request, dict(result, content="wrong")))
        self.assertIsNone(observation(self.request, dict(result, role="user")))
        self.assertIsNone(
            observation(
                dict(self.request, tool_calls=self.request["tool_calls"] * 2), result
            )
        )

    def test_earlier_successful_edit(self):
        request = call(path="source", command="str_replace")
        header = "The file source has been edited. " + HEADER + "a snippet of source:\n"
        display = observation(
            request, tool(header + rows("here", start=24) + "Review.\n")
        )
        self.assertEqual(display, Display("source", "str_replace", "here", 24))

    def test_create_requires_success_and_separate_analysis(self):
        request = call(path="source", command="create", file_text="start\nold\nend")
        self.assertIsNone(
            observation(request, tool("File created successfully at: other"))
        )
        source = observation(request, tool("File created successfully at: source"))
        proposed = predict("start\nnew\nend", [source])
        self.assertEqual(proposed["creates"], source.text)
        self.assertIsNone(proposed["primary"])

    def test_stitch_only_in_sensitivity(self):
        memory = [
            Display("a", "view", "h\nA", 3),
            Display("a", "str_replace", "B\nf", 4),
            Display("a", "view", "after", 8),
            Display("a", "create", "ignore", 1),
        ]
        self.assertEqual(stitch(memory), ("h\nB\nf", "after"))
        out = predict("h\nother\nf", memory)
        self.assertEqual(out["primary"], "h")
        self.assertEqual(out["stitched"], "h\nB\nf")
        self.assertEqual(corpus(memory, MAIN), ("after", "B\nf", "h\nA"))


class Ranking(unittest.TestCase):
    def test_unequal_width(self):
        result = retrieve("start\nnew\nend", ["start\nold\nold\nend\nnext"])
        self.assertEqual(result["primary"], "start\nold\nold\nend")
        self.assertEqual(result["fixed"], "start\nold\nold")
        self.assertEqual(result["prefix"], "start")

    def test_recency_and_first_occurrence(self):
        choices = ["a\n1\nb\na\n2\nb", "a\n3\nb"]
        self.assertEqual(retrieve("a\nX\nb", choices)["primary"], "a\n1\nb")

    def test_coverage_before_recency(self):
        choices = ["a\n1\nb\nc", "a\n2\nb\nc"]
        self.assertEqual(retrieve("a\n2\nb\nc", choices)["primary"], choices[1])

    def test_ngram_aligns_anchor(self):
        output = retrieve("new\nanchor\nfinish", ["noise\nbegin\nanchor\nend"])
        self.assertEqual(output["primary"], "begin\nanchor\nend")
        self.assertIsNone(output["ends"])
        self.assertIsNone(output["prefix"])
        self.assertIsNone(retrieve("x\nanchor", ["anchor"])["ngram"])

    def test_blank_anchor_is_skipped_only_for_ngram(self):
        answer = retrieve("\nold\n", ["\noriginal\n"])
        self.assertEqual(answer["primary"], "\noriginal\n")
        self.assertIsNone(answer["ngram"])

    def test_no_evidence(self):
        self.assertTrue(all(v is None for v in retrieve("untouched", []).values()))

    def test_randomized_independent_rankings(self):
        rng = Random(101)

        def text():
            return "\n".join(
                rng.choices(
                    ("", "a", "ab", "z", "  ", "a", "abc", "é"), k=rng.randint(1, 8)
                )
            )

        for _ in range(400):
            history = [
                (
                    rng.choice(("view", "create", "str_replace")),
                    rng.randint(1, 5),
                    text(),
                )
                for _ in range(rng.randrange(6))
            ]
            new = text()
            data = [Display("path", op, value, n) for op, n, value in history]
            self.assertEqual(
                list(predict(new, data).values()), audit.candidates(new, history)
            )


class Accounting(unittest.TestCase):
    def test_length_limited_whole_proposal(self):
        self.assertEqual(outcome(10, (50, 9), 32), (0, 0, 0, 0))
        self.assertEqual(outcome(50, (10, 9), 32), (1, 0, 10, 10))
        self.assertEqual(outcome(32, (32, 32), 32), (1, 1, 32, 32))

    def test_partial_credit_and_bonus(self):
        self.assertEqual(outcome(8, (3, 3)), (1, 0, 3, 4))
        self.assertEqual(outcome(8, (9, 0)), (1, 0, 9, 1))
        self.assertEqual(outcome(8, (8, 8)), (1, 1, 8, 8))
        self.assertEqual(outcome(8, (0, 0)), (0, 0, 0, 0))
        self.assertEqual(common([1, 2, 3], [1, 2, 4]), 2)

    def test_charge_all_blocks_and_gate(self):
        result = prices(
            Counter(attempts=2, draft_tokens=14, matched_tokens=8, partial_avoided=10),
            3,
            100,
        )
        self.assertEqual(result["complete_pct"]["4"], 0.0)
        self.assertEqual(result["partial_pct"]["4"], 2.0)
        self.assertEqual(result["linear_pct"]["0.5"], -10.0)

    def test_exploratory_choice_uses_availability_only(self):
        event = Event(
            *([0] * 13), {"primary": (6, 0), "ends": (6, 0), "fixed": (12, 12)}
        )
        self.assertEqual(rows_by_policy(event)[1][-1], (6, 0))
        event.proposals["ends"] = (0, 0)
        self.assertEqual(rows_by_policy(event)[1][-1], (12, 12))

    def test_numbering_is_order_invariant(self):
        points = [(b"b", b"y", [50]), (b"a", b"z", [10]), (b"a", b"t", [5])]
        self.assertEqual(list(number(points)), [[0, 0, 5], [0, 1, 10], [1, 2, 50]])

    def test_protocol_checksums(self):
        verify()


if __name__ == "__main__":
    unittest.main()
