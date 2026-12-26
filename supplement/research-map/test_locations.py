"""Fast synthetic tests, with no participant edits or untrusted code."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import shared
from shared import packet, work, ROOT
import locator
import locations
import effect
import trial


TARGET = """TOP = 0

@decorate
class Example:
    @another
    async def match(self, val):
        return val + TOP

    def other(self):
        def inner():
            return 7
        return inner()
"""


class Blocks(unittest.TestCase):
    def test_nesting(self):
        a = locator.ranges(TARGET)
        self.assertEqual(a[1], ("<module>", 1, 1))
        self.assertNotIn(2, a)
        self.assertEqual(a[3], ("Example", 3, 12))
        self.assertEqual(a[5], ("Example.match", 5, 7))
        self.assertEqual(a[11], ("Example.other.inner", 10, 11))
        self.assertEqual(a[12], ("Example.other", 9, 12))

    def test_stack(self):
        x = locator.locate(TARGET, "TOP", [10, 6])
        self.assertTrue(x.startswith(locator.HEADER+"Example.match 5-7 6\n"))
        self.assertEqual(x.count("Example.match "), 1)
        self.assertNotIn("return val", x)
        self.assertNotIn("async def", x)

    def test_no_direct_evidence(self):
        self.assertEqual(locator.locate(TARGET, "unknown"), "")
        self.assertEqual(locator.locate("# match\n", "match"), "")

    def test_overflow(self):
        rec = packet.PathRecorder("example.py")
        rec.lines.update([11, 10, 11])
        self.assertIn("Example.other.inner", locator.locate(TARGET, "", bad=rec))
        rec.overflow = True
        self.assertEqual(locator.locate(TARGET, "", bad=rec), "")

    def test_direct_and_full(self):
        a = packet.PathRecorder("x")
        b = packet.PathRecorder("x")
        a.lines.update([6,7,10,11])
        b.lines.update([6,7,10,11])
        a.edges.update([(10,11)])
        b.edges.update([(10,12)])
        x = locator.locate(TARGET, "", bad=a, good=b)
        self.assertTrue(x.startswith(locator.HEADER + "Example.other.inner 10-11 10\n"))
        self.assertEqual(x.count("Example.other.inner "), 1)

    def test_byte_limit(self):
        text = "def café():\n    return 7\n"
        full = locator.locate(text, "", [1])
        size = len(full.encode())
        self.assertGreater(size, len(full))
        self.assertEqual(locator.locate(text, "", [1], budget=size), full)
        self.assertEqual(locator.locate(text, "", [1], budget=size-1), "")
        self.assertEqual(locator.locate(text, "", [1], budget=0), "")
        for bad in [-1, locator.LIMIT+1]:
            with self.assertRaises(ValueError):
                locator.locate(text, "", budget=bad)

    def test_max_rows(self):
        text = "".join(f"def n{i}(): return match\n" for i in range(20))
        out = locator.locate(text, "match")
        self.assertEqual(len(out.removeprefix(locator.HEADER).splitlines()),8)
        self.assertLessEqual(len(out.encode()), locator.LIMIT)


class Adapter(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        (self.base/"example.py").write_text("def plus(a):\n    return a\n")
        (self.base/"sample.py").write_text(
            "from unittest import TestCase\nfrom example import plus\n"
            "class Test(TestCase):\n"
            "    def test_bad(self): self.assertEqual(plus(1),2)\n"
            "    def test_ok(self): self.assertEqual(plus(2),2)\n")

    def invoke(self, *args):
        return subprocess.run([sys.executable, "-E", "-s", "-S", "-B",
                               str(ROOT/"locations.py"), "example.py", "--issue", "plus", *args],
                              cwd=self.base, capture_output=True, timeout=10)

    def test_static(self):
        (self.base/"example.py").write_text("raise RuntimeError\ndef plus(a):\n    return a\n")
        p = self.invoke()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(b"plus 2-3 2", p.stdout)
        self.assertNotIn(b"RuntimeError", p.stdout)

    def test_dynamic(self):
        p = self.invoke("--failing", "sample.Test.test_bad", "--passing", "sample.Test.test_ok")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(b"plus 1-2", p.stdout)
        self.assertLessEqual(len(p.stdout), locator.LIMIT)
        self.assertNotIn(b"AssertionError", p.stdout)

    def test_invalid_pair(self):
        self.assertNotEqual(self.invoke("--passing", "sample.Test.test_ok").returncode,0)
        p = self.invoke("--failing","sample.Test.test_ok","--passing","sample.Test.test_bad")
        self.assertNotEqual(p.returncode,0)
        self.assertIn(b"expected one failing",p.stderr)
        p = self.invoke("--failing","sample.Test.test_bad","--passing","sample.Test.test_bad")
        self.assertNotEqual(p.returncode,0)
        self.assertIn(b"comparison test must pass",p.stderr)

    def test_external_file(self):
        with self.assertRaises(ValueError):
            locations.suggest(self.base/"example.py", "plus")

    def test_limit(self):
        self.assertNotEqual(self.invoke("--budget", "386").returncode, 0)


class Design(unittest.TestCase):
    def test_plan(self):
        plan = trial.order()
        self.assertEqual(len({r["id"] for r in plan}),84)
        for panel,keys,n in (("transfer",trial.NEW,3),("repeat",trial.REPEAT,2)):
            rows = [v for v in plan if v["panel"] == panel]
            arms = set(trial.ARMS if n == 3 else ("plain", "paths"))
            for key in keys:
                group = [r for r in rows if r["task"] == key]
                self.assertEqual([r["block"] for r in group], list(range(1,n+1)))
                self.assertEqual({r["arm"] for r in group}, arms)
            for j in range(1,n+1):
                sizes = [sum(v["block"]==j and v["arm"]==k for v in rows) for k in arms]
                self.assertLessEqual(max(sizes) - min(sizes),1)

    def test_weighted_effect(self):
        d = effect.stats((2,7,1,200, 8,2,100))
        self.assertEqual(d,(3,0.75,-0.5,1,-0.5))
        self.assertEqual(effect.stats((1,3,0,2,4,1,1))[:2],(None,None))

    def test_bootstrap(self):
        pairs = [(dict(task=i, module=i, ops=3, solved=1, bytes=2),
                  dict(task=i, module=i, ops=4, solved=1, bytes=4)) for i in range(3)]
        with patch.object(effect,"COUNT", 64):
            x = effect.bootstrap(pairs,"task")
        self.assertEqual(x["relative"]["interval"],[-.25,-.25])
        self.assertEqual(x["per_solve"]["leave_one"],[-1,-1])

    def test_undefined(self):
        self.assertEqual(effect.describe([None, None]),dict(interval=None, undefined=2))
        self.assertEqual(effect.describe([1, None]),dict(interval=[1,1], undefined=1))


if __name__ == "__main__":
    unittest.main()
