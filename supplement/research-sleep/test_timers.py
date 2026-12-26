"""Deterministic synthetic checks only. No archive or child processes."""

import json
import unittest
from collections import Counter
from itertools import permutations, product

from analyze import analyze, inventory, numeric, overview, task_effect
from timers import SECOND, Trial, alignment, date_second, discard, leading, project, utc

BASE = "2026-12-26T00:00:"


def ts(t):
    return BASE + f"{t:02d}" + "+00:00"


def frame(t=0, nominal=10, key="a", separator=";"):
    return {
        "source": "agent",
        "timestamp": ts(t),
        "tool_calls": [
            {
                "function_name": "Bash",
                "tool_call_id": key,
                "arguments": {"command": "sleep " + str(nominal) + separator + "date"},
            }
        ],
        "observation": {
            "results": [
                {
                    "source_call_id": key,
                    "extra": {
                        "tool_result_is_error": False,
                        "tool_result_metadata": {
                            "tool_use_result": {
                                "interrupted": False,
                                "stdout": "Sat Dec 26 00:00:10 UTC 2026",
                                "stderr": "",
                            }
                        },
                    },
                }
            ]
        },
    }


def result(step):
    return step["observation"]["results"][0]


def info(step):
    return result(step)["extra"]["tool_result_metadata"]["tool_use_result"]


def run_frames(*frames, until=12):
    steps = [*frames, {"source": "agent", "timestamp": ts(until)}]
    return project(steps, Trial(0, 0, 1, 50 * SECOND), utc(ts(0)), utc(ts(50)))


def fixture(task, rank, grade, t, w):
    return Trial(
        task,
        rank,
        grade,
        t * SECOND,
        Counter(
            compatible_us=w * SECOND,
            compatible=int(w > 0),
            detected_us=w * SECOND,
            detected=int(w > 0),
        ),
    )


class Extraction(unittest.TestCase):
    def test_leading(self):
        for inp, us in [
            ("1", SECOND),
            ("13s", 13 * SECOND),
            ("0.01m", 600_000),
            ("1.000001h", 3_600_003_600),
            ("0.000001", 1),
        ]:
            self.assertEqual(leading(" \t sleep\t" + inp), (us, "", False))
        for suffix in [
            "0",
            "-1",
            "2e3",
            ".3",
            "2d",
            "12.",
            "12.3456789",
            "10000000",
            "1 2",
        ]:
            self.assertIsNone(leading("sleep " + suffix))
        self.assertIsNone(leading("other;sleep " + "1"))
        for sep in [";", "\n", "&", "&&"]:
            self.assertEqual(
                leading("sleep 2" + sep + "date -u"), (2 * SECOND, sep, True)
            )
        self.assertFalse(leading("sleep 2" + ";" + "otherdate")[2])

    def test_clock_format(self):
        self.assertEqual(
            date_second("  \nSat Dec 26 00:00:10 UTC 2026 \n"), utc(ts(10))
        )
        for fixture in [
            "Sun Dec 26 00:00:10 GMT 2026",
            "Sat Dec 26 00:00:10 CST 2026",
            "Sat Dec 26 00:00:10 UTC 2026\nextra",
            "Sat Dec 32 00:00:10 UTC 2026",
            "",
        ]:
            self.assertIsNone(date_second(fixture))

    def test_date_evidence_independent(self):
        c = run_frames(frame(), until=9).counts
        self.assertEqual(
            (
                c["short"],
                c["compatible"],
                c["date_read"],
                c["date_intersects"],
                c["date_near"],
            ),
            (1, 0, 1, 0, 1),
        )
        a = frame()
        info(a)["stdout"] = "Sat Dec 26 00:00:09 UTC 2026"
        c = run_frames(a, until=10).counts
        self.assertEqual((c["date_intersects"], c["date_near"]), (0, 1))
        c = run_frames(frame(), until=10).counts
        self.assertEqual((c["compatible"], c["date_intersects"]), (1, 1))

    def test_clean_disjoint(self):
        t = run_frames(frame(), frame(10, key="b"), until=22)
        self.assertEqual(t.counts["compatible_gap_us"], 22 * SECOND)
        for k in ("compatible", "within60", "empty_stderr", "no_background"):
            self.assertEqual(t.counts[k], 2)
            self.assertEqual(t.counts[k + "_us"], 20 * SECOND)
        self.assertEqual(inventory([t])["compatible_fraction"], 1)

    def test_repeated_id(self):
        self.assertEqual(run_frames(frame(), frame(10), until=22).counts["unclear"], 2)

    def test_result_guards(self):
        a = frame()
        result(a)["source_call_id"] = "wrong"
        self.assertEqual(run_frames(a).counts["unclear"], 1)
        a = frame()
        info(a).pop("interrupted")
        self.assertEqual(run_frames(a).counts["unclear"], 1)
        a = frame()
        a["observation"]["results"] *= 2
        self.assertEqual(run_frames(a).counts["unclear"], 1)
        a = frame()
        result(a)["extra"]["tool_result_is_error"] = True
        self.assertEqual(run_frames(a).counts["error"], 1)
        info(a)["interrupted"] = True
        self.assertEqual(run_frames(a).counts["interrupted"], 1)
        info(a).update(timedOutAfterMs=5000, backgroundTaskId="synthetic")
        c = run_frames(a).counts
        for key in (
            "background",
            "flag_background",
            "flag_error",
            "flag_interrupted",
            "flag_timed_out",
        ):
            self.assertEqual(c[key], 1)
        self.assertEqual(c["interrupted"], 0)

    def test_timeout(self):
        for limit, key in [
            (10_000, "compatible"),
            (9999, "timeout_short"),
            (None, "unclear"),
            (True, "unclear"),
            ("10", "unclear"),
        ]:
            a = frame()
            a["tool_calls"][0]["arguments"]["timeout"] = limit
            self.assertEqual(run_frames(a).counts[key], 1)
        a = frame()
        info(a)["timedOutAfterMs"] = 13000
        self.assertEqual(run_frames(a).counts["timed_out"], 1)

    def test_background_and_multiple(self):
        for sep, key in [("&", "background"), ("&&", "conditional")]:
            self.assertEqual(run_frames(frame(separator=sep)).counts[key], 1)
        b = frame(10, key="b")
        b["tool_calls"][0]["arguments"].update(command="other", run_in_background=True)
        c = run_frames(frame(), b).counts
        self.assertEqual((c["compatible"], c["no_background"]), (1, 0))
        a = frame()
        a["tool_calls"].extend(b["tool_calls"])
        self.assertEqual(run_frames(a).counts["multiple"], 1)

    def test_race(self):
        for extra in [{"is_sidechain": True}, {"agent_id": "synthetic"}]:
            b = {"timestamp": ts(10), "source": "agent", "extra": extra}
            self.assertEqual(run_frames(frame(), b).counts["side_agent"], 1)
        b = {
            "timestamp": ts(10),
            "source": "agent",
            "tool_calls": [{"function_name": "Agent"}],
        }
        self.assertEqual(run_frames(frame(), b).counts["side_agent"], 1)
        a = frame()
        result(a)["subagent_trajectories"] = [{}]
        self.assertEqual(run_frames(a).counts["side_agent"], 1)

    def test_atif_delegation(self):
        a = frame()
        result(a)["subagent_trajectory_ref"] = [{"trajectory_id": "synthetic"}]
        self.assertEqual(run_frames(a).counts["side_agent"], 1)

    def test_step_time(self):
        for t in (ts(20), BASE + "10", None, "invalid"):
            b = {"timestamp": t, "source": "agent"}
            self.assertEqual(
                run_frames(frame(), b, until=15).counts["clock_invalid"], 1
            )
        for b in [
            {"timestamp": ts(11), "source": "user"},
            {"timestamp": ts(0), "source": "agent"},
        ]:
            self.assertEqual(run_frames(frame(), b).counts["no_adjacent"], 1)
        self.assertEqual(run_frames(frame(), until=51).counts["no_adjacent"], 1)

    def test_discard(self):
        self.assertEqual(
            json.loads(
                '{"message":{},"extra":{"reasoning_content":{}}}', object_hook=discard
            ),
            {"extra": {}},
        )

    def test_control(self):
        data = [
            (d * SECOND, g * SECOND)
            for d, g in [(10, 11), (10, 80), (20, 79), (90, 150)]
        ]
        cnt = Counter()
        alignment(cnt, data)
        scores = []
        for assignment in permutations(d for d, _ in data):
            matched = [
                d
                for d, (_, g) in zip(assignment, data, strict=True)
                if d <= g <= d + 60 * SECOND
            ]
            scores.append((len(matched), sum(matched)))
        for key, i in (("shuffle", 0), ("shuffle_us", 1)):
            self.assertAlmostEqual(cnt[key], sum(s[i] for s in scores) / len(scores))
            self.assertEqual(cnt["varied_" + key], cnt[key])


class Arithmetic(unittest.TestCase):
    def test_exact_envelope(self):
        s = [fixture(0, 0, 1, 100, 40), fixture(0, 1, 0, 20, 4)]
        o = [fixture(0, 0, 0, 15, 5), fixture(0, 1, 1, 70, 6)]
        m = overview(numeric([task_effect(s, o)]))
        self.assertEqual(m["H"], (22 - 5.5) / 2)
        gs = []
        for drops in product((0, 1), repeat=4):
            a, b, c, d = [
                t.duration / SECOND - v * t.counts["compatible_us"] / SECOND
                for t, v in zip(s + o, drops, strict=True)
            ]
            gs.append((a + b - c - d) / 4)
        self.assertEqual(m["envelope"], [min(gs), max(gs)])
        self.assertEqual((m["G"], m["R"]), (gs[0], gs[-1]))
        self.assertNotEqual(
            task_effect(s, o)["H"], task_effect(s, o, aligned=True)["H"]
        )

    def test_rank_subset(self):
        s = [fixture(i, 0, 1, 2, 1) for i in range(3)] + [
            fixture(0, 1, 1, 5, 2),
            fixture(3, 0, 1, 4, 1),
        ]
        o = [fixture(i, 0, 1, 3, 0) for i in range(3)]
        d = analyze({"S": s, "O": o})
        self.assertEqual(d["own"]["S"]["tasks"], 4)
        self.assertEqual(d["primary"]["tasks"], 3)
        self.assertEqual(d["primary"]["pairs"], 4)
        self.assertEqual(d["shared_ranks"]["paired"]["pairs"], 3)
        self.assertEqual(d["shared_ranks"]["product"]["G"], -1)
        self.assertAlmostEqual(d["primary"]["H"], 3.5 / 3)

    def test_both_fail(self):
        row = task_effect([fixture(0, 0, 0, 100, 90)], [fixture(0, 0, 0, 22, 2)])
        self.assertEqual((row["G"], row["H"], row["R"]), (0, 0, 0))
        self.assertIsNone(overview(numeric([row]))["H_over_G"])


if __name__ == "__main__":
    unittest.main()
