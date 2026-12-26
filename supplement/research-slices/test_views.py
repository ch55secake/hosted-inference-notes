"""Generated fixtures for the view service, ranking and exact calculations."""
import sys
import unittest

import analyze
import cases
import grade
import packet
import prepare
import work


class Views(unittest.TestCase):
    def test_selector_union(self):
        src = "abc\ndef\ngh i\nABC\n"
        self.assertEqual(work.read(src, ["2-3", "AB", "3"]), "".join(
            packet.numbered(i+1, line) for i, line in enumerate(src.splitlines())))

    def test_read_limit(self):
        text = ("z" * 223 + "\n") * 90
        out = work.read(text, ["1-90"])
        self.assertIn("display limit", out)
        self.assertLessEqual(len(out.split("[display limit")[0].encode()), 12288)

    def test_no_and_invalid_hit(self):
        self.assertTrue(work.read("a\nB\n", ["x"]).startswith("[no matching"))
        for sel in ([], ["2-1"], ["="]):
            with self.assertRaises(ValueError):
                work.read("a\nb", sel)

    def test_ambiguous_noop_overlap(self):
        for edits in ([{"old": "b", "new": "a"}], [{"old": "a", "new": "a"}],
                      [{"old": "ab", "new": "x"}, {"old": "bb", "new": "x"}],
                      [], [{"new": "x"}], [{"old": 32, "new": ""}]):
            with self.assertRaises(ValueError):
                work.apply_edits("abbc", edits)

    def test_shared_original(self):
        self.assertEqual(work.apply_edits("1 2", [
            {"old": "2", "new": "1"}, {"old": "1", "new": "2"}]), "2 1")

    def test_utf8_and_budget(self):
        src = "".join("src_" + str(n) + " = '🌤'\n" for n in range(90))
        for n in (0, 8, 20, 60, 342, 2048, 3200):
            out = packet.packet(src, "src_77", budget=n)
            self.assertLessEqual(len(out.encode()), n)
            self.assertEqual(len(out.splitlines()), len(set(out.splitlines())))
        with self.assertRaises(ValueError):
            packet.packet("x", "x", budget=-1)

    def test_stack_order(self):
        self.assertEqual(packet.anchors("q\na\nb\nc\n", "", (4, 3, 1))[:3], [1, 3, 4])
        self.assertEqual(packet.anchors("# abc\n\nz\n", "abc"), [3])

    def test_fall_back(self):
        bad = packet.PathRecorder("lib.py")
        good = packet.PathRecorder("lib.py")
        bad.lines[2] = 81
        bad.overflow = True
        src = "example1\nexample2\n"
        self.assertEqual(packet.packet(src, "example1", (), bad, good),
                         packet.packet(src, "example1"))

    def test_shared_predecessor(self):
        left, right = packet.PathRecorder("p"), packet.PathRecorder("p")
        left.lines.update([1,2,3])
        right.lines.update([1,2,4])
        left.edges[2,3] = right.edges[2,4] = 1
        self.assertEqual(packet.anchors("a\nb\nc\nd", "", (), left, right)[0], 2)

    def test_trace_slot_restored(self):
        self.assertIsNone(sys.gettrace())
        with self.assertRaisesRegex(ValueError, "end"):
            with packet.PathRecorder("p") as cap:
                with self.assertRaises(RuntimeError):
                    with packet.PathRecorder("q"):
                        self.fail()
                exec(compile("a=1\nb=2\n", "p", "exec"), {})
                raise ValueError("end")
        self.assertIsNone(sys.gettrace())
        self.assertEqual(cap.events, 2)
        self.assertEqual(cap.edges[(1,2)], 1)

    def test_trace_filter_and_limit(self):
        with packet.PathRecorder("p", 1) as cap:
            exec(compile("a=1\nb=2\n", "q", "exec"), {})
            self.assertFalse(cap.lines)
            exec(compile("a=1\nb=2\n", "p", "exec"), {})
        self.assertTrue(cap.overflow)
        self.assertFalse(cap.lines)
        self.assertFalse(cap.edges)

    def test_exact_sign(self):
        self.assertEqual(analyze.exact(0,0), 1)
        self.assertEqual(analyze.exact(8,0), 1/128)
        self.assertEqual(analyze.exact(3,5), analyze.exact(5,3))

    def test_schedule(self):
        from collections import Counter
        plan = prepare.order()
        self.assertEqual(len(plan), 54)
        orders = Counter(tuple(i["arm"] for i in plan if i["task"] == k)
                         for k in cases.CASES)
        self.assertEqual(len(orders), 6)
        self.assertEqual(set(orders.values()), {3})

    def test_receipt_tamper(self):
        meta = {"prompt_bytes": 5, "prompt_sha256": "h", "id":"mock"}
        start = {"cmd":["issue"], "ok":True, "size":5, "sha256":"h"}
        end = {"cmd":["read","1"], "ok":True, "size":7, "sha256":"h"}
        with self.assertRaises(AssertionError):
            grade.check_receipts([start,end], "abc\n", meta, False)

    def test_all_sources(self):
        for k in cases.CASES:
            src = cases.source(k)
            self.assertNotEqual(src, cases.source(k, True))
            self.assertGreater(len(src.splitlines()), 400)


if __name__ == "__main__":
    unittest.main()
