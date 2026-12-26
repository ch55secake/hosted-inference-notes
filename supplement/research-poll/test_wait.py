import subprocess
import sys
import threading
import unittest
from contextlib import contextmanager

from quiet_wait import Waiter


@contextmanager
def launch(code):
    with subprocess.Popen(
        [sys.executable, "-I", "-S", "-B", "-c", code],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as p:
        try:
            yield Waiter(p)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()


class WaitTests(unittest.TestCase):
    def test_quiet(self):
        with launch("import time;time.sleep(.07);print('end')") as w:
            event = w.collect(20, extra_if_empty_ms=1500)
            self.assertEqual(
                (event.reason, event.returncode, event.stdout, event.stderr),
                ("exit", 0, b"end\n", b""),
            )
            self.assertTrue(event.extended)
            self.assertRaises(RuntimeError, w.collect, 100)

    def test_timeout_and_resume(self):
        with launch("import time;time.sleep(.12);print(2)") as w:
            self.assertEqual(w.collect(15).reason, "timeout")
            a = w.collect(10, extra_if_empty_ms=20)
            self.assertEqual(a.reason, "timeout")
            self.assertIsNone(a.returncode)
            self.assertTrue(a.extended)
            self.assertGreaterEqual(a.elapsed_ns, 30_000_000)
            self.assertEqual(w.collect(2000).stdout, b"2\n")

    def test_progress(self):
        with launch(
            "import os,time;os.write(2,b'err');time.sleep(.30);os.write(1,b'ok')"
        ) as w:
            event = w.collect(130, extra_if_empty_ms=1000)
            self.assertEqual(
                (event.extended, event.stderr, event.stdout), (False, b"err", b"")
            )
            result = w.collect(1500)
            self.assertEqual(
                (result.stdout, result.stderr, result.returncode), (b"ok", b"", 0)
            )

    def test_nonzero_and_closed_pipes(self):
        with launch(
            "import os,time;os.close(1);os.close(2);time.sleep(.06);os._exit(3)"
        ) as w:
            event = w.collect(1000)
            self.assertEqual(
                (event.reason, event.returncode, event.stdout), ("exit", 3, b"")
            )

    def test_cancel_then_resume(self):
        with launch("import time;time.sleep(.2);print('ok')") as w:
            cancel = threading.Event()
            timer = threading.Timer(0.05, cancel.set)
            timer.start()
            try:
                event = w.collect(10, extra_if_empty_ms=1000, cancel=cancel)
            finally:
                timer.join()
            self.assertEqual(event.reason, "cancel")
            self.assertIsNone(event.returncode)
            self.assertEqual(w.collect(1000).stdout, b"ok\n")

    def test_cancel_before_call(self):
        with launch("print('ok')") as w:
            stopped = threading.Event()
            stopped.set()
            self.assertEqual(w.collect(2000, cancel=stopped).reason, "cancel")
            self.assertEqual(w.collect(1000).stdout, b"ok\n")

    def test_chunk_bound(self):
        with launch(
            "import os\nfor i in range(40):\n os.write(1,b'a'*4096)\n os.write(2,b'b'*4096)"
        ) as w:
            out = []
            err = []
            for _ in range(400):
                event = w.collect(3000, max_bytes=1001)
                self.assertLessEqual(len(event.stdout) + len(event.stderr), 1001)
                out.append(event.stdout)
                err.append(event.stderr)
                if event.reason == "exit":
                    break
                self.assertEqual(event.reason, "limit")
            self.assertEqual(event.returncode, 0)
            self.assertEqual(b"".join(out), b"a" * (4096 * 40))
            self.assertEqual(b"".join(err), b"b" * (4096 * 40))

    def test_arguments(self):
        with launch("pass") as w:
            for opts in (
                {"yield_ms": -1},
                {"yield_ms": 0},
                {"yield_ms": True},
                {"yield_ms": 1, "max_bytes": 0},
                {"yield_ms": 1, "extra_if_empty_ms": -1},
            ):
                self.assertRaises(ValueError, w.collect, **opts)
            self.assertEqual(w.collect(1000).returncode, 0)

    def test_bad_handle(self):
        with subprocess.Popen(
            [sys.executable, "-I", "-c", "pass"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
        ) as p:
            self.assertRaises(ValueError, Waiter, p)


if __name__ == "__main__":
    unittest.main()
