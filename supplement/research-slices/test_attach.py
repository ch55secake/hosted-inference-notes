"""Integration with a real unittest runner on a generated, trusted toy project."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEST_CODE = """
import toy
import unittest
class Check(unittest.TestCase):
    def test_yes(self):
        self.assertEqual(toy.label(1), '1 thing')
    def test_no(self):
        print('private test output')
        self.assertEqual(toy.label(2), '2 things')
    def test_error(self):
        toy.label(-1)
    def test_unrelated(self):
        self.fail()
    def test_write(self):
        from pathlib import Path
        toy.label(1)
        Path('toy.py').write_text('changed')
        self.fail()
"""
TARGET = """
def label(n):
    local_value_not_for_display = str(n * 12345678)
    if n < 0:
        raise ValueError('negative')
    return str(n) + ' thing'
"""


class Adapter(unittest.TestCase):
    def attempt(self, f="no", good="yes", limit=140, ok=True):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "toy.py").write_text(TARGET)
            (path / "checks.py").write_text(TEST_CODE)
            cmd = [sys.executable, "-E", "-s", "-S", "-B", str(HERE / "attach.py"),
                   "toy.py", f"checks.Check.test_{f}", f"checks.Check.test_{good}",
                   "--issue", "plural labels", "--budget", str(limit)]
            r = subprocess.run(cmd, cwd=tmp, text=True, capture_output=True, timeout=15)
            self.assertEqual(r.returncode, 0 if ok else 2, r.stderr)
            self.assertNotIn("private test output", r.stdout + r.stderr)
            self.assertNotIn("24691356", r.stdout + r.stderr)
            if not ok:
                self.assertEqual(r.stdout, "")
            return r.stdout

    def test_assertion(self):
        response = self.attempt(limit=512)
        self.assertIn("return str(n)", response)
        self.assertLessEqual(len(response.encode()), 512)

    def test_error(self):
        self.assertIn("raise ValueError", self.attempt(f="error"))

    def test_pair_required(self):
        self.attempt(f="yes", ok=False)
        self.attempt(good="no", ok=False)

    def test_no_execution(self):
        self.attempt(f="unrelated", ok=False)

    def test_source_changed(self):
        self.attempt(f="write", ok=False)

    def test_budget(self):
        self.attempt(limit=2049, ok=False)
        self.attempt(limit=1, ok=False)


if __name__ == "__main__":
    unittest.main()
