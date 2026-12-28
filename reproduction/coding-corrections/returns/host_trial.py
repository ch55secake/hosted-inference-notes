"""A pinned terminal caller on a disposable project with loopback-only replies."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from client_trial import OUTPUT, PROGRAM, TEST, WATCH, capture, delivered, notices
from schedules import hosts
from server_trial import cleanup, options, probe

HOST = "d4abe6656c9290cd4871c39e0f186305f1c6c93c093df50fc0093489b8a4b99b"
SUBMIT = "Check submitted."
ASK = "Run the unit price test once. Report its verdict. Wait for the result before you finish."


SIGNAL = "Local process exit "
RUNNER = WATCH.replace(
    "for _ in range(1400):",
    'Path("armed.txt").write_text("yes")\nfor _ in range(1400):',
).replace(
    'print("Checked unit price.",flush=True)',
    'print("Checked unit price.",flush=True)\nprint("Local process exit "+str(z.returncode),flush=True)',
)


class Terminal(probe.Handler):
    def reply(self):
        s = self.server
        assert (
            self.client_address[0] == "127.0.0.1"
            and self.path == "/v1/chat/completions"
        )
        assert self.headers.get("Authorization") == "Bearer " + probe.KEY
        size = int(self.headers["Content-Length"])
        assert 0 < size < 1500000
        raw = self.rfile.read(size)
        query = json.loads(raw)
        assert probe.SENTINEL.encode() not in raw
        assert query["stream"] and len(s.req) < 7
        slot = len(s.req)
        if query["model"] == "title":
            s.names += 1
            assert s.names <= 2
            answer = "Unit price verification"
        else:
            assert query["model"] == "solve" and ASK.encode() in raw
            s.req.append(query)
            answer = s.task.act(query, slot)
        body = probe.frame(answer, slot)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if isinstance(answer, str) and answer == SUBMIT:
            s.task.submitted = time.monotonic_ns()
        self.wfile.write(body)
        self.wfile.flush()


class Plan:
    def __init__(self, work, mode, bad, hold):
        self.work = work
        self.mode = mode
        self.bad = bad
        self.hold = hold
        self.release = None
        self.thread = None
        self.seen = 0
        self.submitted = None
        self.armed = None
        self.ready = threading.Event()
        self.verdict = "The test failed." if bad else "The test passed."

    def gate(self, hold):
        for _ in range(1200):
            if (self.work / "armed.txt").read_text() == "yes":
                self.armed = time.monotonic_ns()
                self.ready.set()
                break
            time.sleep(0.005)
        if not self.ready.is_set():
            return
        time.sleep(hold / 1000)
        self.release = time.monotonic_ns()
        (self.work / "gate.txt").write_text("1")

    def start(self):
        assert self.thread is None
        self.thread = threading.Thread(target=self.gate, args=(self.hold,))
        self.thread.start()

    def act(self, doc, slot):
        if slot == 0:
            return [("read", dict(path="price.txt"))]
        if slot == 1:
            if self.mode != "early":
                self.start()
            return [
                ("shell", dict(command=PROGRAM, background=self.mode != "foreground"))
            ]
        matches = [
            m
            for m in doc["messages"]
            if m["role"] in ("user", "tool") and OUTPUT in str(m.get("content"))
        ]
        if matches:
            assert len(matches) == 1 and (self.work / "ended.txt").read_text() == str(
                int(self.bad)
            )
            message = str(matches[0]["content"])
            assert (SIGNAL + "0" in message) != (SIGNAL + "1" in message)
            self.seen += 1
            return "The test failed." if SIGNAL + "1" in message else "The test passed."
        assert slot == 2 and self.mode != "foreground"
        if self.mode == "early":
            self.gate(0)
            for _ in range(1000):
                if (self.work / "ended.txt").read_text():
                    break
                time.sleep(0.005)
            assert (self.work / "ended.txt").read_text() == str(int(self.bad))
            time.sleep(self.hold / 1000)
        else:
            assert self.ready.wait(6)
        return SUBMIT


def measure(mode, bad, hold):
    assert sys.flags.isolated and sys.flags.dont_write_bytecode and __debug__
    assert mode in ("early", "pending", "native", "foreground")
    oc = shutil.which("opencode")
    host = shutil.which("caelum")
    assert (
        host
        and Path(host).is_absolute()
        and probe.digest(Path(host).read_bytes()) == HOST
    )
    assert (
        Path(oc).resolve()
        == Path(
            shutil.which("opencode", path="/usr/bin:/bin:/opt/homebrew/bin")
        ).resolve()
    )
    os.umask(0o077)
    with probe.project() as folder:
        profile = folder / "profile"
        for k in ("home", "tmp", "data", "config/opencode", "state", "cache"):
            (profile / k).mkdir(parents=True)
        work = folder / "work"
        initial = {
            "price.txt": "19\n" if bad else "20\n",
            "observe.py": RUNNER,
            "armed.txt": "",
            "ticket_test.py": TEST,
            "gate.txt": "0",
            "ended.txt": "",
        }
        for k, v in initial.items():
            (work / k).write_text(v)
        t = Plan(work, mode, bad, hold)
        with probe.Receiver(("127.0.0.1", 0), Terminal) as s:
            s.task = t
            s.codes = []
            s.req = []
            s.names = 0
            thread = threading.Thread(
                target=lambda: s.serve_forever(0.025), daemon=True
            )
            thread.start()
            try:
                cfg = probe.settings(s.server_port, True, "supplied")
                cfg["agents"]["build"]["permissions"].append(
                    dict(action="shell", resource="*", effect="allow")
                )
                (profile / "config/opencode/opencode.jsonc").write_bytes(
                    probe.pack(cfg)
                )
                cmd, opts = options(folder, profile)
                opts["env"]["OPENCODE_SERVER_PASSWORD"] = opts["env"][
                    "OPENCODE_PASSWORD"
                ]
                native = cmd + [
                    "run",
                    "--format",
                    "json",
                    "--model",
                    "lab/solve",
                    "--agent",
                    "build",
                    ASK,
                    "--standalone",
                ]
                caller = cmd[:-1] + [host, "--provider", "opencode", "run", ASK]
                cli = subprocess.Popen(
                    native if mode == "native" else caller,
                    stdin=subprocess.DEVNULL,
                    **opts,
                )
                try:
                    output, log = cli.communicate(timeout=18)
                    when = time.monotonic_ns()
                    at_exit = (work / "ended.txt").read_text()
                    emitted = output
                    waits = 0
                    if mode == "native":
                        events = [
                            json.loads(line) for line in output.splitlines() if line
                        ]
                        waits = sum(e["type"] == "background_wait" for e in events)
                        emitted = "".join(
                            e["part"]["text"] for e in events if e["type"] == "text"
                        ).encode()
                finally:
                    cleanup(cli)
                if cli.returncode or s.codes:
                    print(
                        cli.returncode,
                        s.codes,
                        s.names,
                        len(s.req),
                        [
                            k
                            for k in (
                                "provider",
                                "opencode",
                                "denied",
                                "connect",
                                "timeout",
                                "closed",
                                "configuration",
                                "HTTP",
                                "invalid",
                                "auth",
                            )
                            if k.encode() in log
                        ],
                        file=sys.stderr,
                    )
                    raise RuntimeError("disposable host exited without a result")
                if t.thread:
                    t.thread.join(4)
                assert t.release is not None
                time.sleep(1)
                assert not s.codes
                saved = capture(profile)
                assert (work / "price.txt").read_text() == initial["price.txt"]
                return dict(
                    mode=mode,
                    exit=int(bad),
                    delay=hold,
                    requests=len(s.req),
                    titles=s.names,
                    shown=emitted.count(t.verdict.encode()) == 1,
                    wrong=(b"The test passed." if bad else b"The test failed.")
                    in emitted,
                    submitted=SUBMIT.encode() in emitted,
                    host_exit=cli.returncode,
                    waits=waits,
                    release_before_exit=when >= t.release,
                    done_at_exit=at_exit == str(int(bad)),
                    submitted_before_release=bool(
                        t.submitted and t.submitted < t.release
                    ),
                    release_to_exit_us=(when - t.release) // 1000,
                    armed_to_release_us=(t.release - t.armed) // 1000,
                    verdict=t.seen,
                    returned=(work / "ended.txt").read_text() == str(int(bad)),
                    notice=len(notices(saved)),
                    delivered=sum(bool(delivered(doc)) for doc in s.req),
                    reported=sum(
                        m.get("finish") == "stop"
                        for kind, m, _ in saved
                        if kind == "assistant"
                    ),
                )
            finally:
                s.shutdown()
                thread.join()
                if t.thread:
                    t.thread.join(4)


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("expected no argument or smoke")
    for block, mode, code, hold in hosts():
        if sys.argv[1:] and (block or hold != 650 or not code):
            continue
        print(
            json.dumps(
                measure(mode, bool(code), hold) | dict(block=block),
                sort_keys=True,
                separators=(",", ":"),
            ),
            flush=True,
        )
