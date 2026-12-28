"""Independent LF parser, real finite local producer, and all retained client cells."""

import itertools
import json
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))
from signs import hidden_case, simple
from window import View, run


def lines(data):
    parts = data.split(b"\n")
    return [s + b"\n" for s in parts[:-1]] + (parts[-1:] if parts[-1] else [])


def cases(tab):
    return [
        json.loads(s)
        for s in (ROOT / "results" / (tab + ".jsonl")).read_bytes().splitlines()
    ]


class ViewTests(unittest.TestCase):
    def test_all_splits(self):
        n = 0
        for k in range(7):
            for bits in itertools.product((10, 97), repeat=k):
                data = bytes(bits)
                rows = lines(data)
                for side in ("head", "tail"):
                    for count in (1, 2, 3, 7):
                        whole = b"".join(
                            rows[:count] if side == "head" else rows[-count:]
                        )
                        for cap in range(1, 8):
                            wanted = whole[:cap] if side == "head" else whole[-cap:]
                            for j in range(k + 1):
                                v = View(side, count, cap)
                                v.feed(data[:j])
                                v.feed(b"")
                                v.feed(data[j:])
                                q = v.finish(2)
                                self.assertEqual(
                                    (q.shown, q.byte_cut, q.size, q.status),
                                    (wanted, len(whole) > cap, len(data), 2),
                                )
                                self.assertLessEqual(len(v.buf), cap)
                                n += 1
        self.assertEqual(n, 43064)

    def test_bad_limits_and_inert_arguments(self):
        for p in [
            ("head", True, 9),
            ("tail", 1, 0),
            ("other", 1, 1),
            ("head", 100001, 1),
            ("tail", 1, 1048577),
        ]:
            with self.assertRaises(ValueError):
                View(*p)
        with self.assertRaises(ValueError):
            run([], "head", 1, 10)
        arg = "a ; $HOME $(echo unused) *"
        cmd = [
            sys.executable,
            "-ISB",
            "-c",
            "import sys;print(sys.argv[1]);print('x'*300000);print('end');sys.exit(7)",
            arg,
        ]
        v = run(cmd, "head", 1, 1000)
        self.assertEqual(v.shown, (arg + "\n").encode())
        self.assertEqual((v.status, v.byte_cut), (7, False))
        z = subprocess.run(
            [
                sys.executable,
                "-ISB",
                str(ROOT / "checks/window.py"),
                "tail",
                "1",
                "--bytes",
                "8",
                "--json",
                "--",
                *cmd,
            ],
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(z.returncode, 7)
        self.assertEqual(
            json.loads(z.stdout),
            dict(returncode=7, total_bytes=v.size, byte_cut=False, view="end\n"),
        )

    @unittest.skipUnless(
        all(Path(p).is_file() for p in ("/bin/bash", "/usr/bin/grep", "/usr/bin/sed")),
        "Bash and both filters required",
    )
    def test_real_search(self):
        for status in (0, 1, 2, 19):
            for pattern in ("no lines", "a b", "-n"):
                cmd = [
                    "/bin/bash",
                    str(ROOT / "checks/checked-lines.bash"),
                    "2",
                    pattern,
                    "--",
                    sys.executable,
                    "-ISB",
                    "-c",
                    "import sys;print('a b -n\\n'*50000,end='');sys.exit(int(sys.argv[1]))",
                    str(status),
                ]
                p = subprocess.run(
                    cmd, capture_output=True, timeout=10, env={"PATH": "/usr/bin:/bin"}
                )
                self.assertEqual(p.returncode, status)
                self.assertEqual(
                    p.stdout, b"" if pattern == "no lines" else b"a b -n\n" * 2
                )
        for args in [
            [],
            ["zero", "x", "--", "/missing"],
            ["1", "x", "--", "relative"],
            ["1", "two\nrows", "--", "/missing"],
        ]:
            p = subprocess.run(
                ["/bin/bash", str(ROOT / "checks/checked-lines.bash"), *args],
                capture_output=True,
                timeout=4,
            )
            self.assertEqual(p.returncode, 125)

    def test_markers(self):
        for rejected in (
            "x='pytest | tail'",
            "pytest || tail",
            "pytest | tail; exit 0",
            "printf 'pytest\\n' | head",
            "pytest | grep x | sort",
            "pytest && echo hi | head",
        ):
            self.assertIsNone(simple(rejected))
        cmd = "cd app && pytest -q 2>&1 | tail -n 9"
        self.assertEqual(simple(cmd), "pytest -q")
        d = hidden_case(cmd, "1 failed", True)
        self.assertEqual(d["merged_adverse_ok"], 1)
        self.assertEqual(d["prefix_n"], 0)
        self.assertEqual(
            hidden_case("pytest | grep FAIL | head", "1 failed", None)[
                "search_unknown"
            ],
            1,
        )
        self.assertEqual(
            hidden_case("pytest | head", "1 failed", False)["test_adverse_ok"], 0
        )


class RecordTests(unittest.TestCase):
    def test_factorials(self):
        trials = cases("checks")
        suites = cases("framework")
        search = cases("filtered")
        self.assertEqual((len(trials), len(suites), len(search)), (96, 72, 48))
        both = ("head", "tail")
        rules = ("plain", "pipefail", "drain", "view")
        for tab, x in (("checks", trials), ("framework", suites), ("filtered", search)):
            expected = {0: [], 1: []}
            for r in x:
                p = r["case"]
                y = (
                    p,
                    r.get("n", r.get("lines")),
                    r.get("side", r.get("query")),
                    r["rule"],
                )
                expected[r["block"]].append(y)
                self.assertEqual(
                    r["reference"], {"pass": 0, "wrong": 1, "syntax": 2}[p]
                )
                good = r["exit"] == r["reference"] and r["complete"]
                if tab == "checks":
                    self.assertEqual((r["requests"], r["displays"]), (2, 1))
                    visible = r["delivered"]
                else:
                    self.assertEqual(r["correct"], good)
                    visible = r["visible"]
                self.assertTrue(visible)
                self.assertEqual(r["matched"], visible and good)
                if tab == "framework":
                    self.assertGreater(r["us"], 0)
                    self.assertGreater(r["delta_bytes"], r["output"])
                    self.assertEqual(
                        r["truncated"], r["rule"] == "direct" and r["n"] == 4096
                    )
            self.assertEqual(expected[0], expected[1][::-1])
            self.assertEqual(len(set(expected[0])), len(expected[0]))
            if tab == "checks":
                cells = set(
                    itertools.product(
                        ("pass", "wrong", "syntax"), (2, 24576), both, rules
                    )
                )
            elif tab == "framework":
                cells = set(
                    itertools.product(("pass", "wrong"), (32, 4096), both, rules)
                ) | set(
                    itertools.product(
                        ("pass", "wrong"), (32, 4096), ("all",), ("direct",)
                    )
                )
            else:
                cells = set(
                    itertools.product(
                        ("pass", "wrong"),
                        (None,),
                        ("all", "absent", "diagnostic"),
                        ("plain", "pipefail", "drain", "separate"),
                    )
                )
            self.assertEqual(set(expected[0]), cells)
        for tab, ref in (
            (trials, dict(plain=6, pipefail=18, drain=24, view=24)),
            (suites, dict(direct=8, plain=6, pipefail=10, drain=16, view=16)),
            (search, dict(plain=4, pipefail=4, drain=8, separate=12)),
        ):
            self.assertEqual(Counter(r["rule"] for r in tab if r["matched"]), ref)


if __name__ == "__main__":
    unittest.main()
