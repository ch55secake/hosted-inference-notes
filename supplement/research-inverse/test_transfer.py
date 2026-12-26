"""Synthetic tests of the ordered transfer and the separately scored path diagnostic."""

import unittest

from decoder import HEADER, Display
from test_inverse import call, rows, tool
from transfer import choices, first_fields, measure, ordered, visible
from transfer_score import summarize_event


class Transfer(unittest.TestCase):
    def setUp(self):
        self.source = "first\nold\nlast"
        self.edited = "first\nnew\nlast"
        self.view = call(path="a", command="view")
        self.reply = tool(HEADER + "a:\n" + rows(*self.source.split("\n")))
        self.request = call(
            command="str_replace", new_str=self.edited, old_str=self.source, path="a"
        )

    def test_two_fields_only(self):
        head = '{"command":"str_replace","new_str":"a\\"b"'
        self.assertEqual(first_fields(head), (1, None, 'a"b'))
        self.assertEqual(
            first_fields(head), first_fields(head + ",broken trailing JSON")
        )
        self.assertIsNone(first_fields('{"command":"str_replace","path":"a"}'))

    def test_path_not_yet_available(self):
        memory = {"a": [Display("a", "view", self.source)]}
        head = '{"command":"str_replace","new_str":"first\\nnew\\nlast"'
        proposal = ordered(head, memory, "a")
        self.assertEqual(proposal[2], "a")
        self.assertEqual(proposal, ordered(head + ',"other":42}', memory, "a"))
        self.assertEqual(ordered(head, memory, None)[3], (None, None, None))

    def test_harness_wrapper(self):
        wrapped = dict(self.reply, content="OBSERVATION:\n" + self.reply["content"])
        self.assertEqual(visible(self.view, wrapped, "sweagent").text, self.source)
        self.assertIsNone(visible(self.view, wrapped, "openhands"))

    def test_counterfactual_requires_future_path(self):
        other = call(path="b", command="view")
        evidence = tool(HEADER + "b:\n" + rows("other"))
        msgs = [self.view, self.reply, other, evidence, self.request]
        result = measure(msgs, "openhands")
        data = summarize_event(result[-1][0])
        self.assertEqual(data["right_path"], 0)
        self.assertEqual(data["alternative_hits"], 0)
        self.assertEqual(data["alternative_known_path"], 1)

    def test_single_call_ordered_hits(self):
        result = measure([self.view, self.reply, self.request], "openhands")
        data = summarize_event(result[-1][0])
        self.assertEqual(data["right_path"], 1)
        self.assertEqual(data["alternative_hits"], 1)

    def test_unexpected_tail_is_a_miss(self):
        extra = dict(self.request, tool_calls=self.request["tool_calls"] * 2)
        result = measure([self.view, self.reply, extra], "openhands")
        data = summarize_event(result[-1][0])
        self.assertEqual(data["triggers"], 1)
        self.assertEqual(data["alternative_attempts"], 1)
        self.assertEqual(data["alternative_hits"], 0)

    def test_fallback_uses_width_and_pair_wins_when_available(self):
        visible = [Display("a", "view", self.source)]
        self.assertEqual(
            choices("first\ninserted", visible), ("first", "first\nold", "first\nold")
        )
        self.assertEqual(
            choices("first\nlast", visible), (self.source, "first\nold", self.source)
        )


if __name__ == "__main__":
    unittest.main()
