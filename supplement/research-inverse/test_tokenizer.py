# /// script
# requires-python = ">=3.12"
# dependencies = ["tokenizers==1.0.1"]
# ///
"""Run synthetic causality and Unicode checks with the pinned public vocabulary."""

import sys
import unittest
from hashlib import sha256
from pathlib import Path

from decoder import (
    CLOSE,
    END,
    HEADER,
    NEW,
    OLD,
    OPEN,
    STOP,
    Display,
    check_vocab,
    drafts,
    propose,
    trigger,
)
from evaluate import evaluate
from measure import VOCAB_HASH, measure
from test_inverse import call, rows, tool

ROOT = None


class Streaming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if ROOT is None:
            raise unittest.SkipTest(
                "pass the vocabulary directory to test_tokenizer.py"
            )
        from qwen import assistant
        from tokenizers import Tokenizer

        source = ROOT / "tokenizer.json"
        assert sha256(source.read_bytes()).hexdigest() == VOCAB_HASH
        cls.encoder = Tokenizer.from_file(str(source)).compile()
        cls.render = staticmethod(assistant)
        check_vocab(cls.encoder)
        cls.path = "example"
        cls.old = "first\nold\nline\nlast"
        cls.new = "first\nnew\nlast"
        cls.prefix = OPEN + cls.path + CLOSE + NEW + cls.new + CLOSE

    def ids(self, text):
        return self.encoder.encode(text).ids

    def test_does_not_consume_future_token(self):
        def cut():
            yield from self.ids(self.prefix)
            raise AssertionError("read future token")

        memory = {"example": [Display(self.path, "view", self.old)]}
        n, path, new, proposals = propose(cut(), memory, self.encoder)
        self.assertEqual(
            (n, path, new), (len(self.ids(self.prefix)), self.path, self.new)
        )
        self.assertEqual(proposals["primary"], self.ids(OLD + self.old + END))

    def test_contradictory_continuations_same_decision(self):
        memory = {"example": [Display(self.path, "view", self.old)]}
        cases = [
            OLD + self.old + END,
            OLD + "wrong" + END,
            "<parameter=unexpected>\n" + END,
        ]
        events = [
            propose(iter(self.ids(self.prefix + t)), memory, self.encoder)
            for t in cases
        ]
        self.assertEqual(events, [events[0]] * len(events))

    def test_other_path_cannot_supply_old_text(self):
        event = propose(
            iter(self.ids(self.prefix)),
            {"elsewhere": [Display("elsewhere", "view", self.old)]},
            self.encoder,
        )
        self.assertEqual(event[3]["primary"], [])

    def test_ordinary_turn_and_partial_delimiter(self):
        for text in (self.prefix[:-1], "hello" + STOP, STOP + self.prefix):
            self.assertIsNone(trigger(iter(self.ids(text)), self.encoder))

    def test_independent_prefix_and_suffix_encoding(self):
        for new in (
            "",
            "z",
            "\n",
            "\r\n",
            "\n\n",
            "   ",
            "\t\t",
            "αβ",
            "界",
            "cafe\u0301",
        ):
            pre = (
                "Earlier explanation.\n" + OPEN + self.path + CLOSE + NEW + new + CLOSE
            )
            for old in ("", self.old, "\t\n\n", "Å", "🧩\n"):
                suffix = OLD + old + END
                stream = self.ids(pre + suffix)
                cut, _, _ = trigger(iter(stream), self.encoder)
                self.assertEqual(self.ids(pre), stream[:cut])
                self.assertEqual(self.ids(suffix), stream[cut:])

    def test_interior_stop_abstains(self):
        self.assertEqual(
            drafts("before" + STOP + "after", [], self.encoder)["copy"], []
        )

    def trajectory(self, old, display):
        return [
            call(path=self.path, command="view"),
            tool(HEADER + self.path + ":\n" + rows(*display.split("\n"))),
            call(path=self.path, new_str=self.new, old_str=old, command="str_replace"),
        ]

    def test_different_receipts_do_not_change_proposals(self):
        msgs = self.trajectory(self.old, self.old)
        yes, _ = evaluate(
            [*msgs, tool("The file example has been edited. ")],
            self.encoder,
            self.render,
        )
        no, _ = evaluate([*msgs, tool("error")], self.encoder, self.render)
        self.assertEqual((yes[-1][0][4], no[-1][0][4]), (1, 0))
        self.assertEqual(yes[-1][0][13:], no[-1][0][13:])

    def test_unexpected_fields_charge_an_attempt(self):
        msgs = self.trajectory(self.old, self.old)
        msgs[-1] = call(path=self.path, new_str=self.new, command="str_replace")
        result, _ = evaluate(msgs, self.encoder, self.render)
        event = result[-1][0]
        d, k = event[13]
        self.assertEqual(event[3], 0)
        self.assertGreater(d, k)

    def test_normalization_can_preserve_tokens_and_change_bytes(self):
        old = "first\ncafé\nlast"
        decomposed = "first\ncafe\u0301\nlast"
        self.assertNotEqual(old.encode(), decomposed.encode())
        self.assertEqual(self.ids(OLD + old + END), self.ids(OLD + decomposed + END))
        msgs = self.trajectory(old, decomposed)
        with self.assertRaises(AssertionError):
            measure(msgs, self.encoder, self.render)
        result, stats = evaluate(msgs, self.encoder, self.render)
        event = result[-1][0]
        self.assertEqual(event[7], 1)
        self.assertEqual(stats["would_fail_locked_diagnostic"], 1)
        self.assertEqual(stats["primary_raw_mismatches"], 1)
        self.assertEqual(stats["primary_token_hits"], 1)
        self.assertEqual(event[13], [event[1] - event[2]] * 2)

    def test_original_and_amended_record_identical_on_ordinary_text(self):
        msgs = self.trajectory(self.old, self.old)
        amended, stats = evaluate(msgs, self.encoder, self.render)
        self.assertEqual(measure(msgs, self.encoder, self.render), amended)
        self.assertEqual(stats["checked_against_locked_record"], 1)


if __name__ == "__main__":
    ROOT = Path(sys.argv.pop(1))
    unittest.main()
