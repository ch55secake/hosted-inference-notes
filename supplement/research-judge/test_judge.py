"""Synthetic header, accounting and independent exhaustiveness checks."""

import json
import math
import unittest
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, permutations, product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import acquire_terminal
import evaluate as ev
import panels
import receipts as rx
from panels import Trial

WALL = "Wall time: 0.12 seconds\n"


def direct(code=0):
    return (
        f"Chunk ID: 33fa\n{WALL}Process exited with code {code}\nOriginal token count: 5\nOutput:\n"
    )


def trial(h, y, t):
    return Trial(tuple(rx.Status("direct", int(i < h)) for i in range(3)), y, t, True)


class Receipts(unittest.TestCase):
    def accepted(self, text, want):
        self.assertEqual(rx.parse(text), want)
        self.assertEqual(rx.independent(text), want)

    def test_bounded_headers(self):
        wrapped = WALL + "Output:\nExit code: -11\n" + WALL + "Output:"
        self.accepted(wrapped, rx.Status("wrapped", -11))
        self.accepted(direct(5), rx.Status("direct", 5))
        self.accepted(direct(0) + direct(1), rx.Status("direct", 0))
        self.accepted(direct(0) + wrapped, rx.Status("direct", 0))
        self.accepted(direct(-9).rstrip("\n"), rx.Status("direct", -9))
        self.accepted(
            direct().replace("exited with code 0", "running with session ID 99"), rx.RUNNING
        )
        for text in [
            None,
            [],
            123,
            "",
            direct()[:17],
            "body\n" + direct(1),
            WALL + "Output:\nbody\n" + wrapped,
            direct("1.0"),
            direct("two"),
            direct("1\n"),
            direct().replace("0.12", "..."),
            wrapped + "x",
        ]:
            self.accepted(text, rx.UNKNOWN)

    def test_receipt_order(self):
        events = [
            ("request", "a", "exec_command"),
            ("request", "b", "write_stdin"),
            ("result", "b", direct(8)),
            ("result", "a", direct(0)),
        ]
        h = rx.match_events(events, Counter())
        self.assertEqual([t.code for t in h], [8, 0])
        self.assertEqual(rx.errors(h, 1), 0)
        self.assertEqual(rx.errors(h), 1)

    def test_duplicates_and_unknowns(self):
        call = ("request", "a", "exec_command")
        got = ("result", "a", direct(9))
        for events in [
            [got],
            [call],
            [got, call],
            [call, call, got],
            [call, got, got],
            [("request", "a", "other"), got],
        ]:
            self.assertFalse(rx.match_events(events, Counter()))
        h = [
            rx.Status("direct", -9),
            rx.UNKNOWN,
            rx.Status("wrapped", 1),
            rx.Status("direct", 0),
            rx.RUNNING,
        ]
        self.assertEqual(rx.errors([]), 0)
        self.assertEqual(rx.errors(h, 2), 1)
        self.assertEqual(rx.errors(h, None), 2)
        self.assertEqual(rx.errors(h, 3, direct=True), 1)
        self.assertEqual(rx.errors(h, 4, pessimistic=True), 3)


class Projection(unittest.TestCase):
    def test_selected_grade_bytes(self):
        src = {
            "case": "case123",
            "model": "gpt-6.3-astra",
            "attempt": 1,
            "requested_model": "openai/gpt-6.3-astra",
            "resolved_model": "gpt-6.3-astra",
            "harness": "Codex CLI",
            "harness_version": "codex-cli 0.166.0",
            "submitted": True,
            "solve_seconds": 12.34,
            "reward": 0,
        }
        raw = b"".join(
            (json.dumps({**src, "attempt": i, "reward": int(i == 2)}) + "\n").encode()
            for i in (1, 2, 3)
        )
        # Malformed out-of-scope records must never reach JSON decoding.
        raw += b'{"case":"case998","model":"gpt-6.3-astra",invalid}\n'
        raw += b'{"case":"case123","model":"unrelated",invalid}\n'
        wanted = {("case123", i): (int(i == 2), 12340000) for i in range(1, 4)}
        with patch.object(panels.fetch, "cases", return_value=["case123"]):
            compact = panels.compact(wanted)
            with (
                patch.object(panels, "INDEX", sha256(raw).hexdigest()),
                patch.object(panels, "GRADE", sha256(compact).hexdigest()),
            ):
                self.assertEqual(panels.project(raw), wanted)
                self.assertEqual(panels.project(compact), wanted)
                with self.assertRaises(ValueError):
                    panels.project(raw + b"!")
                with (
                    TemporaryDirectory() as temp,
                    patch.object(panels.fetch, "get", return_value=raw),
                    patch("builtins.print"),
                ):
                    root = Path(temp)
                    panels.fetch_index(root)
                    self.assertEqual((root / "grades.json").read_bytes(), compact)

    def test_atif_retrieval_confirms_public_visibility(self):
        raw = b'{"synthetic":true}'
        trial = {"id": "abc", "job_id": "test", "task_name": "example"}
        detail = {
            **trial,
            "job_visibility": "public",
            "trajectory_path": "trials/abc/trajectory.json",
        }
        jobs = (
            {"example": {0: trial}},
            {"abc": {"has_trajectory": True}},
            {"abc": {"sha256": sha256(raw).hexdigest()}},
        )
        with (
            TemporaryDirectory() as temp,
            patch.object(acquire_terminal, "reader") as lib,
            patch.object(acquire_terminal, "jobs", return_value=jobs),
            patch.object(acquire_terminal, "terminal_panel", return_value=([], {"trials": 1})),
            patch("builtins.print"),
        ):
            client = lib.return_value.ReadOnly.return_value.anonymous.return_value
            client.detail.return_value = json.dumps({**detail, "job_visibility": "private"})
            with self.assertRaises(ValueError):
                acquire_terminal.obtain(Path(temp))
            client.trajectory.assert_not_called()
            client.detail.return_value = json.dumps(detail)
            client.trajectory.return_value = raw
            acquire_terminal.obtain(Path(temp))
            client.trajectory.assert_called_once_with("abc")
            lib.return_value.write_once.assert_called_once_with(
                Path(temp) / "atif" / "test" / "gpt-6.3-astra" / "abc.json", raw
            )


class Policy(unittest.TestCase):
    def test_before_buy(self):
        for h in range(4):
            for k in ("clear", "fewer", "replace"):
                self.assertEqual(ev.purchase(k, h), h > 0)
                with self.assertRaises(ValueError):
                    ev.purchase(k, h, 1)
        self.assertTrue(ev.choose_second("fewer", 2, 1))
        self.assertFalse(ev.choose_second("clear", 2, 1))
        self.assertFalse(ev.choose_second("fewer", 1, 1))

    def test_all_three_slot_tables(self):
        for hs in product(range(4), repeat=3):
            for ys in product(range(2), repeat=3):
                ts = (9, 20, 13)
                g = [trial(h, y, t) for h, y, t in zip(hs, ys, ts, strict=True)]
                (f, s, a), totals = ev.one_task(g)
                first = 2 * sum(ys)
                self.assertEqual(totals["replace"]["gained"], (f - a) * s)
                self.assertEqual(totals["replace"]["lost"], a * (3 - s))
                self.assertEqual(totals["clear"]["gained"], (f - a) * (s - a))
                self.assertEqual(totals["clear"]["lost"], a * (3 - s - f + a))
                self.assertEqual(
                    totals["fewer"]["wins"],
                    sum(ys[i] if hs[i] <= hs[j] else ys[j] for i, j in permutations(range(3), 2)),
                )
                extra = sum(sum(ts) - ts[i] for i, h in enumerate(hs) if h > 0)
                self.assertEqual(totals["replace"]["usec"], 2 * sum(ts) + extra)
                for name in ev.BLIND:
                    r = ev.blind(
                        name, totals["first"], totals["replace"], 6, totals["reliable"]["wins"]
                    )
                    self.assertEqual(r["wins"], first)
                    metric = "usec" if name == "blind_time" else "attempts"
                    self.assertEqual(
                        r[metric], 2 * sum(ts) + extra if metric == "usec" else 6 + 2 * f
                    )

    def test_exact_tail(self):
        for m in range(2, 7):
            for f, s in product(range(m + 1), repeat=2):
                possible = [sum(i < f for i in success) for success in combinations(range(m), s)]
                for a in set(possible):
                    got = ev.conditional([(f, s, a)] * 2, m)
                    self.assertEqual(got["total"], len(possible) ** 2)
                    self.assertEqual(
                        got["tail"], sum(x + y <= 2 * a for x in possible for y in possible)
                    )

    def test_blind_fallback_at_zero(self):
        g = [trial(1, 0, 1), trial(0, 0, 2), trial(1, 0, 3)]
        _, a = ev.one_task(g)
        self.assertIsNone(
            ev.blind("blind_time", a["first"], a["replace"], 6, 0)["seconds_per_success"]
        )


def brute_space(data, alphabet):
    """Enumerate all purchase and acceptance maps without using the bound."""
    pairs = [
        (sum(v.code != 0 for v in x.history), sum(v.code != 0 for v in y.history), x, y)
        for task in data
        for x, y in permutations(task, 2)
    ]
    max_gains = 0
    best = math.inf
    mincost = math.inf
    # -1 stops. A nonnegative bit mask buys and accepts exactly the marked second states.
    for policy in product(range(-1, 2**alphabet), repeat=alphabet):
        t = w = base = extra = 0
        for a, b, x, y in pairs:
            t += x.usec
            base += x.success
            if policy[a] == -1:
                w += x.success
            else:
                t += y.usec
                extra += y.usec
                w += y.success if policy[a] & (1 << b) else x.success
        if w:
            best = min(best, Fraction(t, w))
        if w > base:
            mincost = min(mincost, Fraction(extra, w - base))
        max_gains = max(max_gains, w - base)
    return float(best / 1e6), max_gains, float(mincost / 1e6) if math.isfinite(mincost) else None


class Envelope(unittest.TestCase):
    def compare(self, data, alphabet):
        observed = ev.ceiling(data, "count")
        best, gains, increment = brute_space(data, alphabet)
        self.assertAlmostEqual(observed["best_seconds_per_success"], best, places=12)
        self.assertEqual(observed["max_gains"], gains)
        if increment is None:
            self.assertIsNone(observed["cheapest_increment_seconds"])
        else:
            self.assertAlmostEqual(observed["cheapest_increment_seconds"], increment, places=12)

    def test_two_tasks_binary_exhaustive(self):
        # 240 nonempty panels, each under all 25 policies.
        for ys in product(range(2), repeat=4):
            if not any(ys):
                continue
            for hs in product(range(2), repeat=4):
                g = [trial(h, y, t) for h, y, t in zip(hs, ys, (10, 51, 9, 4), strict=True)]
                self.compare([g[:2], g[2:]], 2)

    def test_three_distinct_states(self):
        # 56 panels, each under all 729 deterministic policies.
        for ys in product(range(2), repeat=3):
            if not any(ys):
                continue
            for ts in product((8, 39), repeat=3):
                self.compare([[trial(h, ys[h], ts[h]) for h in range(3)]], 3)

    def test_tied_alert_can_hide_a_pass(self):
        g = [trial(1, 0, 10), trial(1, 1, 10)]
        self.assertEqual(ev.ceiling([g], "count")["max_gains"], 0)
        self.assertEqual(ev.ceiling([g], "slot")["max_gains"], 1)


if __name__ == "__main__":
    unittest.main()
