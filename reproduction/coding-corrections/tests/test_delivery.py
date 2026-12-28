"""Adversarial joins, result order and call completion from entirely invented inputs."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "returns"), str(ROOT)]
import contrasts
import demonstrate as fixture
import ledger
import resume
import timing
from finalize import Boundary
from inbox import Order


def count(events=None, builds=None, op=timing.reduce):
    data = fixture.events() if events is None else events
    raw = fixture.launches() if builds is None else builds
    return op([(("s", "p"), data)], timing.in_memory(raw))


class Match(unittest.TestCase):
    def test_example(self):
        x = count()
        self.assertEqual(x["confirmed_async"]["n"], 3)
        before = x["confirmed_cross_zero"]
        self.assertEqual(before["before_last_1000"], 1)
        self.assertEqual(before["before_last_2000"], 0)
        self.assertEqual(before["last_in_flight_1000"], 1)
        self.assertEqual(before["last_inside_1000"], 1)
        self.assertEqual(before["last_absolute_1000"], 0)
        self.assertEqual(before["last_message_1000"], 0)

    def test_ambiguity(self):
        b = fixture.launches()
        x = count(builds=b + [b[0] | dict(id=4)])
        self.assertEqual(x["join_async"]["ambiguous"], 1)
        self.assertNotIn("linked_cross_zero", x)
        twice = timing.reduce(
            [((i, 2), fixture.events()) for i in (1, 2)], timing.in_memory(b)
        )
        self.assertNotIn("linked_async", twice)

    def test_status_exit_directory_and_time(self):
        for fields in (
            dict(exit_code=1),
            dict(exit_code=None),
            dict(exit_code=False),
            dict(root="/else"),
            dict(total_ns=-10),
            dict(total_ns=None),
            dict(total_ns=3200 * ledger.MS),
        ):
            with self.subTest(fields=fields):
                builds = fixture.launches()
                builds[0].update(fields)
                x = count(builds=builds)
                self.assertEqual(x["join_async"]["primary"], 3)
                self.assertNotIn("linked_cross_zero", x)
                self.assertEqual(
                    x["join_async"].get("missing", 0),
                    int("exit_code" in fields and type(fields["exit_code"]) is not int),
                )
        self.assertIsNone(ledger.direct("printf test"))
        self.assertEqual(
            ledger.direct("nova --quiet run -- pytest -q"), ["pytest", "-q"]
        )

    def test_disagreement(self):
        a = fixture.events()
        a[2]["body"] += "\nnova history show 4"
        x = count(a)
        self.assertEqual(x["join_async"]["conflict"], 1)
        self.assertNotIn("linked_cross_zero", x)
        a[2]["body"] = ""
        x = count(a)
        self.assertIn("linked_cross_zero", x)
        self.assertNotIn("confirmed_cross_zero", x)

    def test_edit_times_missing(self):
        data = fixture.events()
        data[1]["parts"][0]["time"].pop("ran")
        x = count(data)["confirmed_cross_zero"]
        self.assertEqual(x["ordered"], 0)
        self.assertNotIn("before_last_1000", x)

    def test_selection_window(self):
        for dt in (-2, -1, 0, 100, 101, 200, 500, 501, 2000, 30000, -30000):
            b = fixture.launches()
            b[0]["started_ns"] = (1460 + dt) * ledger.MS
            g = count(builds=b)["join_cross_zero"]
            for name, expected in (
                ("primary", -1 <= dt <= 500),
                ("quick", -1 <= dt <= 100),
                ("broad", -1 <= dt <= 2000),
                ("minus", dt == -30000),
                ("plus", dt == 30000),
            ):
                self.assertEqual(g.get(name, 0), int(expected and dt > -1460))
        ev = fixture.events()
        ev[0]["parts"][0]["time"]["ran"] += 30040
        self.assertEqual(count(ev)["join_cross_zero"]["minus"], 1)

    def test_diagnostic(self):
        x = count(op=contrasts.reduce)
        q = x["next_discord"]
        for k in (
            "row",
            "near_error",
            "near_coordinate",
            "inside",
            "removed_no_readd",
            "further_clean",
            "confirmed",
        ):
            self.assertEqual(q[k], 1)
        a = fixture.events()
        a[4]["body"] = a[4]["body"].replace(
            "4 | return subtotal + 2", "some return subtotal + 2 text"
        )
        data = count(a, op=contrasts.reduce)["next_discord"]
        self.assertEqual(data["partial"], 1)
        self.assertNotIn("row", data)
        a[2]["body"] += "\nreturn subtotal + 2"
        self.assertNotIn("substring", count(a, op=contrasts.reduce)["next_discord"])

    def test_break_ends_membership(self):
        a = fixture.events()
        v = a[:2] + [fixture.finished(3, "Sent.")] + a[2:]
        self.assertEqual(count(v)["join_async"]["n"], 2)
        x = count(v, op=resume.extra)
        self.assertEqual(x["across"]["confirmed"], 1)
        self.assertEqual(x["within"]["n"], 2)
        self.assertEqual(resume.session(v)["reports"]["continued"], 1)
        v.insert(3, dict(kind="break"))
        self.assertNotIn("across", count(v, op=resume.extra))
        self.assertFalse(resume.session(v)["reports"]["continued"])

    def test_timing_union(self):
        a = fixture.events()
        part = fixture.tool("shell", command="nova --compact pytest -q", key="other")
        part["time"] = dict(ran=3150, created=3100, completed=3400)
        extra = fixture.event(2, "a", "a", part) | dict(wd="/demo")
        a[1]["parts"][0]["time"].update(created=7080, ran=7100, completed=7150)
        a[1]["message"]["time"].update(
            created=5100, firstToken=5150, streamed=7190, completed=7300
        )
        a[2]["created"] = 7800
        later = fixture.notice("other", 0) | dict(
            created=7801, body="nova history logs 9"
        )
        b = fixture.launches()[0]
        d = count(
            [a[0], extra, a[1], a[2], later],
            [b, b | dict(id=9, started_ns=3200 * ledger.MS)],
        )
        self.assertEqual(d["confirmed_async"]["calls_1000"], 2)
        self.assertEqual(d["union_confirmed_all_1000"]["n"], 1)


class Invocation(unittest.TestCase):
    def watch(self, stream=None):
        q = Boundary()
        for line in fixture.stream() if stream is None else stream:
            q.feed(line)
        return q

    def test_two_stops(self):
        x = self.watch()
        a = x.close(0, drained=True)
        self.assertEqual((a.message, a.line), ("second", 6))
        with self.assertRaises(RuntimeError):
            x.close(0, drained=True)
        with self.assertRaises(RuntimeError):
            x.feed({})

    def test_partial_and_error(self):
        rows = list(fixture.stream())
        for ev in (
            rows[:-1],
            rows[1:],
            rows + [{}],
            [],
            rows + rows,
            rows + [None],
            rows + [dict(type="error")],
        ):
            self.assertIsNone(self.watch(ev).close(0, drained=True))
        for code, drained in [(1, True), (-1, True), (False, True), (0, False), (0, 1)]:
            self.assertIsNone(self.watch().close(code, drained=drained))

    def test_explicit_wait(self):
        rows = list(fixture.stream())
        wait = dict(type="background_wait", sessionID="sample", jobs=[{}])
        self.assertIsNone(self.watch(rows[:3] + [wait]).close(0, drained=True))
        done = self.watch(rows[:3] + [wait] + rows[3:]).close(0, drained=True)
        self.assertEqual((done.message, done.line), ("second", 7))
        for wrong in (dict(sessionID="other"), dict(jobs=[]), dict(jobs={})):
            self.assertIsNone(
                self.watch(rows[:3] + [wait | wrong] + rows[3:]).close(0, drained=True)
            )

    def test_pending_at_first_success(self):
        q = Order("sample")
        self.assertEqual(q.status("check"), "unknown")
        rows = list(fixture.queue())
        for k, e in rows[:3]:
            q.feed(k, e)
        q.feed("session.execution.succeeded", dict(sessionID="sample"))
        self.assertEqual(q.status("check"), "launched")
        q.feed(*rows[3])
        self.assertEqual(q.status("check"), "queued")
        for k, e in rows[4:]:
            q.feed(k, e)
        self.assertEqual(q.status("check"), "delivered")
        q.invalidate()
        self.assertEqual(q.status("check"), "unknown")

    def test_foreign(self):
        rows = list(fixture.stream())
        rows[4]["part"]["sessionID"] = "else"
        self.assertIsNone(self.watch(rows).close(0, drained=True))
        rows = list(fixture.stream())
        rows[5]["part"]["reason"] = "tool-calls"
        self.assertIsNone(self.watch(rows).close(0, drained=True))

    def order(self, rows):
        o = Order("sample")
        return [r for kind, data in rows if (r := o.feed(kind, data))]

    def test_linked(self):
        rows = list(fixture.queue())
        (r,) = self.order(rows + [rows[-1]])
        self.assertTrue(r.later_edit)
        self.assertEqual((r.code, r.inbox, r.shell), (0, "entry", "check"))
        (r,) = self.order(rows[:3] + rows[4:7] + [rows[3], rows[7]])
        self.assertFalse(r.later_edit)
        (r,) = self.order(rows[:3] + rows[4:6] + [rows[3], rows[6], rows[7]])
        self.assertFalse(r.later_edit)

    def test_untrusted(self):
        rows = list(fixture.queue())
        m = rows[3][1]["item"]["payload"]["metadata"]
        for key, value in (
            ("exit", True),
            ("source", "file"),
            ("state", "cancelled"),
            ("shellID", "absent"),
        ):
            prev = m[key]
            m[key] = value
            self.assertFalse(self.order(rows))
            m[key] = prev
        rows[3][1]["item"]["type"] = "user"
        self.assertFalse(self.order(rows))

    def test_reused_and_disconnected(self):
        rows = list(fixture.queue())
        for i in (0, 1, 3):
            self.assertFalse(self.order(rows[:i] + [rows[i]] + rows[i:]))
        self.assertFalse(
            self.order(rows[:-1] + [("server.disconnected", {})] + rows[-1:])
        )
        rows[7][1]["sessionID"] = "else"
        self.assertFalse(self.order(rows))


if __name__ == "__main__":
    unittest.main()
