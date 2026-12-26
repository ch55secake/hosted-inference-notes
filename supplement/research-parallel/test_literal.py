"""Differential tests on authored literal text only. No archive imports."""

import random
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from literal import lower

SHELLS = list(dict.fromkeys(("/bin/bash", shutil.which("bash") or "/bin/bash")))
BODIES = (
    "plain text\n",
    "\n\n",
    "quotation ' and \" and \\ and '%s'\nsecond\trow\n",
    "${word} $((5+1)) $(printf ordinary) \u0060printf ordinary\u0060\n",
    "%% %b -e \\n \\0 \\c\nENDx\n END\n",
    "Unicode crème\t数学 • λ Δ\n",
    "q" * 65535 + "\n",
)
FOLLOW = 'printf "<%s/%s/%s/%s>\\n" "$?" "$_" "$LINENO" "${PIPESTATUS[*]}"\nprintf "marker\\n" >&2\nexit 7\n'
BASE = Path(__file__).resolve().parent.parent / ".frontier/parallel"


def script(body, op, lead, reverse, after):
    redirects = ('<<"END" ' + op + ' "sample"') if reverse else (op + " sample <<'END'")
    return lead + "cat " + redirects + "\n" + body + "END" + after


def run_example(shell, directory, text):
    # The wrapper counts external cat lookups in a clean environment. The
    # timed experiment uses the unwrapped binary and no instrumentation.
    target = directory / "sample"
    target.write_bytes(b"initial\n")
    target.chmod(0o640)
    counter = directory / "count"
    counter.write_bytes(b"")
    result = subprocess.run(
        [shell, "--noprofile", "--norc", "-c", text],
        cwd=directory,
        capture_output=True,
        timeout=5,
        check=False,
        env={"PATH": str(directory) + ":/bin:/usr/bin", "LC_ALL": "C"},
    )
    return (
        (
            result.returncode,
            result.stdout,
            result.stderr,
            target.read_bytes(),
            stat.S_IMODE(target.stat().st_mode),
        ),
        len(counter.read_bytes()),
    )


class Prefix(unittest.TestCase):
    def test_rejections(self):
        for bad in (
            "cat > sample <<END\nx\nEND",
            "cat > sample <<-'END'\nx\nEND",
            "cat > sample <<'END'\nx\n END",
            "cat > sample <<'END'\nEND",
            "cat > sample <<'END'\na\0\nEND",
            "cat > sample <<'END'\na\r\nEND",
            "cat > sample <<'END'\n" + "a" * 65536 + "\nEND",
            "cat > sample <<'END'\n" + "'" * 30000 + "\nEND",
            "cat > sample <<'END' && true\na\nEND",
            "cat > /dev/null <<'END'\nx\nEND",
            "cat > ../copy <<'END'\nx\nEND",
            "cat > $file <<'END'\nx\nEND",
            "cat > \"file*.txt\" <<'END'\nx\nEND",
            "cat > .git/data <<'END'\nx\nEND",
            "cd .. && cat > sample <<'END'\nx\nEND",
            "true && cat > sample <<'END'\nx\nEND",
            "cat < sample",
        ):
            self.assertIsNone(lower(bad))

    def test_suffix_and_boundaries(self):
        for body in BODIES:
            for eol in ("", "\n", "\n" + FOLLOW):
                old = script(body, ">", "", False, eol)
                change = lower(old)
                self.assertEqual(change.body, body)
                self.assertEqual(change.suffix, eol.removeprefix("\n"))
                self.assertEqual(change.rewrite().count("\n"), old.count("\n"))
                self.assertTrue(change.rewrite().endswith(change.suffix))

    def test_generated_utf8(self):
        rng = random.Random(62026)
        for _ in range(100):
            body = "".join(rng.choices("' $\\\t%~&;ЖΩx", k=64)) + "\n"
            source = script(body, ">", "", False, "\n")
            changed = lower(source)
            self.assertEqual(changed.body, body)
            self.assertIn(body.replace("'", "'\\''"), changed.rewrite())

    def test_differential(self):
        BASE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=BASE) as folder:
            directory = Path(folder).resolve()
            cat = directory / "cat"
            cat.write_text('#!/bin/sh\nprintf x >> count\nexec /bin/cat "$@"\n')
            cat.chmod(0o700)
            for shell in SHELLS:
                for i, body in enumerate(BODIES):
                    for j, lead in enumerate(("", "cd . && ", "cd .; ")):
                        for op in (">", ">>"):
                            old = script(body, op, lead, (i + j) % 2, "\n" + FOLLOW)
                            new = lower(old).rewrite()
                            first, n = run_example(shell, directory, old)
                            second, m = run_example(shell, directory, new)
                            self.assertEqual((n, m), (1, 0))
                            self.assertEqual(first, second)
                            self.assertEqual(first[0], 7)
                            self.assertIn(b"<0/cat/", first[1])
                            self.assertEqual(
                                first[3],
                                ((b"initial\n" if op == ">>" else b"") + body.encode()),
                            )
                            self.assertEqual(first[4], 0o640)


if __name__ == "__main__":
    unittest.main()
