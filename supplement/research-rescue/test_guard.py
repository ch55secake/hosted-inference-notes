# /// script
# requires-python = ">=3.11"
# dependencies = ["tree-sitter==0.25.2","tree-sitter-bash==0.25.1"]
# ///
"""Synthetic protocol tests. All actions are inert strings."""

import unittest

from audit import read_only
from guard import SUBMIT, TerminalMacro, approved, declared, display
from score import simulate

WRITE = "git diff -- src/util.py > patch.txt"
FILE = frozenset({"src/util.py"})
DIFF = """diff --git a/src/util.py b/src/util.py
index 123abc..456def 100644
--- a/src/util.py
+++ b/src/util.py
@@ -1,2 +1,2 @@
 def item():
-    return 3
+    return 4
"""


def turn(cmd, rc=0, raw=""):
    return {"cmds": [{"cmd": cmd, "rc": rc, "raw": raw}]}


def record(*turns, artifact=DIFF, passed=1):
    return {
        "contract": True,
        "turns": list(turns),
        "txt": artifact,
        "exit_ok": True,
        "exit": "Submitted",
        "hash_ok": True,
        "y": passed,
    }


class Guard(unittest.TestCase):
    def test_explicit(self):
        for prefix in ("", "cd /app && "):
            self.assertEqual(declared(prefix + WRITE), FILE)
            self.assertTrue(approved(FILE, DIFF))

    def test_reject_writers(self):
        for cmd in (
            WRITE + " && cat patch.txt",
            WRITE + "\nls",
            "git diff > patch.txt",
            "git diff -- *.go > patch.txt",
            "git diff -- ../f.py > patch.txt",
            "git diff -- a.py a.py > patch.txt",
            "git diff -- tests/a.py > patch.txt",
            "git diff -- x_test.go > patch.txt",
            "git diff -- a.spec.ts > patch.txt",
            "git diff -- x.json > patch.txt",
            "git diff -- .hidden/z.py > patch.txt",
        ):
            self.assertIsNone(declared(cmd), cmd)

    def test_reject_bad_diff(self):
        for text in (
            "",
            DIFF[:-4],
            DIFF + DIFF,
            DIFF.replace("a/src/util.py", "/dev/null"),
            DIFF.replace("b/src/util.py", "b/src/other.py"),
            DIFF.replace("100644", "120000"),
            DIFF.replace("-1,2", "-1,3"),
            DIFF + "unexpected\n",
            DIFF + "\0\n",
        ):
            self.assertFalse(approved(FILE, text))
        self.assertFalse(approved(FILE | {"more.py"}, DIFF))

    def test_multiple_files(self):
        second = DIFF.replace("src/util.py", "b.go")
        self.assertTrue(approved(FILE | {"b.go"}, second + DIFF))

    def test_display(self):
        for text in (DIFF, "report\n" + DIFF, DIFF + "summary\n"):
            self.assertEqual(display(FILE, text), DIFF)
        self.assertIsNone(display(FILE, DIFF[:-5]))
        self.assertIsNone(display(FILE, DIFF + DIFF))

    def test_audit(self):
        for cmd in (
            "cat patch.txt",
            "cd /app && git diff --check",
            "test -s patch.txt && grep '^+++ b/' patch.txt",
            "sed -n '1,100p' patch.txt && git apply --reverse --check patch.txt",
            "test \"$(grep -c '^diff --git' patch.txt)\" -eq 1",
        ):
            self.assertTrue(read_only(cmd), cmd)
        for cmd in (
            "git apply patch.txt",
            "cat patch.txt > patch.txt",
            "echo ok && git diff --output=patch.txt",
            "sed -i s/a/b/ patch.txt",
            "git add -N x.py",
            'echo "$(touch patch.txt)"',
            "python edit.py",
            "pytest",
            "cat patch.txt; cat other > patch.txt",
        ):
            self.assertFalse(read_only(cmd), cmd)

    def test_archive(self):
        r = record(turn(WRITE), turn("cat patch.txt", raw=DIFF), turn(SUBMIT))
        self.assertEqual(simulate(r, "preflight"), ("observed", 1, 0))
        self.assertEqual(simulate(r, "preview"), ("immediate", 2, 0))
        r["turns"][0]["cmds"][0]["rc"] = 1
        self.assertEqual(simulate(r, "preview"), ("not_armed", 3, 0))

    def test_changed_late(self):
        r = record(
            turn(WRITE),
            turn("cat patch.txt", raw=DIFF),
            turn("python edit.py"),
            turn(SUBMIT),
            artifact=DIFF.replace("return 4", "return 5"),
        )
        self.assertEqual(simulate(r, "preflight"), ("changed", 1, 1))
        self.assertEqual(simulate(r, "preview"), ("unknown", 4, 1))
        r["y"] = 0
        self.assertEqual(simulate(r, "preview"), ("unknown", 4, 0))

    def test_ambiguous(self):
        r = record(turn(WRITE), turn("python check.py"), turn(SUBMIT))
        self.assertEqual(simulate(r, "preflight"), ("unknown", 3, 1))
        self.assertEqual(simulate(r, "preview"), ("not_armed", 3, 0))

    def test_incomplete_display(self):
        # A syntactically complete prefix cannot certify an unseen hunk.
        more = DIFF + "@@ -4 +4 @@\n-a\n+b\n"
        r = record(
            turn(WRITE),
            turn("sed -n '1,8p' patch.txt", raw=DIFF),
            turn(SUBMIT),
            artifact=more,
        )
        self.assertEqual(simulate(r, "preview"), ("declined", 3, 0))

    def test_no_tool_response(self):
        r = record(
            turn(WRITE),
            turn("cat patch.txt", raw=DIFF),
            {"format_error": True, "cmds": []},
            turn(SUBMIT),
        )
        self.assertEqual(simulate(r, "preview"), ("immediate", 2, 0))
        self.assertEqual(simulate(r, "on_error"), ("immediate", 3, 0))

    def test_online(self):
        closed = TerminalMacro("preflight")
        self.assertIsNone(closed.observe(turn(WRITE)))
        self.assertIsNone(closed.finish(DIFF))
        live = TerminalMacro("preview", delegated=True)
        self.assertIsNone(live.observe(turn(WRITE)))
        self.assertEqual(live.observe(turn("cat patch.txt", raw=DIFF)), "compare")
        self.assertIsNone(live.finish(DIFF.replace("return 4", "return 5")))
        self.assertIsNone(live.finish(DIFF))
        other = TerminalMacro("preflight", delegated=True)
        self.assertEqual(other.observe(turn(WRITE)), "inspect")
        self.assertEqual(other.finish(DIFF), SUBMIT)
        self.assertIsNone(other.finish(DIFF))

    def test_refused(self):
        r = record(turn(WRITE), turn("cat patch.txt", raw=DIFF), turn(SUBMIT))
        r["contract"] = False
        for name in ("preflight", "preview", "bare"):
            self.assertEqual(simulate(r, name), ("not_armed", 3, 0))


if __name__ == "__main__":
    unittest.main()
