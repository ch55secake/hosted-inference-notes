"""Enumerated retry orders on a synthetic, order-sensitive file history."""

from unittest import TestCase

from read_orders import summary


def one(label):
    return [("read", (label, "same descriptor"), label)]


class RetryOrders(TestCase):
    def test_two_equal_and_one_changed(self):
        options = summary([one("A"), one("A"), one("B")], {"consistent": 3})
        earlier = options["earlier_trial"]["different"]
        self.assertEqual((earlier["min"], earlier["max"]), (1, 2))
        self.assertEqual(earlier["sum_120"], 160)
        consensus = options["agreement"]["visible_different"]
        self.assertEqual(consensus, {"lexical": 1, "min": 0, "max": 1, "sum_120": 40})

    def test_last_reply_controls_retry(self):
        a = one("A") + one("B")
        b = one("B")
        v = summary([a, b], {"consistent": 2})["earlier_trial"]
        self.assertEqual(v["different"]["lexical"], 0)
        self.assertEqual(v["different"]["max"], 1)
        self.assertEqual(v["predictions"]["sum_120"], 180)

    def test_empty_cell(self):
        v = summary([], {})
        self.assertEqual(v["earlier_trial"]["predictions"]["max"], 0)
