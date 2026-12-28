"""Admit one prompt to a fresh server directly. No run command is attached."""

from __future__ import annotations

import http.client
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from client_trial import TEST, WATCH, Split, Trial, capture, delivered, notices
from server_trial import Tap, probe


def post(port, auth, path, body, method="POST"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=6)
    try:
        c.request(
            method,
            path,
            body=probe.pack(body),
            headers={
                "Authorization": "Basic " + auth,
                "Content-Type": "application/json",
            },
        )
        r = c.getresponse()
        if not 200 <= r.status < 300:
            raise ValueError("local request failed " + str(r.status))
        payload = r.read(1000001)
        assert len(payload) <= 1000000
        return json.loads(payload) if payload else {}
    finally:
        c.close()


class Job(Trial):
    def __init__(self, bad, delay, pending):
        super().__init__("report", bad, delay)
        self.pending = pending
        self.report = threading.Event()
        self.timed_out = False

    def __call__(self, doc):
        if self.pending and len(self.received) == 2:
            assert not delivered(doc)
            self.received.append(False)
            self.report.set()
            return "Check submitted."
        return super().__call__(doc)

    def direct_prompt(self, tap, folder, port, auth):
        assert self.work == folder / "work"
        payload = dict(
            location=dict(directory=str(self.work)),
            agent="build",
            model=dict(providerID="lab", id="solve"),
        )
        record = post(port, auth, "/api/session", payload)["data"]
        sid = record["id"]
        assert re.fullmatch(r"[A-Za-z0-9_-]+", sid)
        tap.session = sid
        base = "/api/session/" + sid
        post(port, auth, base, dict(title=probe.TITLE), "PATCH")
        post(port, auth, base + "/prompt", dict(text=probe.PROMPT))
        if self.pending:
            assert self.report.wait(8)
            for _ in range(400):
                if tap.ends:
                    break
                time.sleep(0.005)
            self.timed_out = not tap.ends
            time.sleep(self.delay / 1000)
            self.opened = time.monotonic_ns()
            (self.work / "gate.txt").write_text("1")
        start = time.monotonic_ns()
        for _ in range(650):
            if (
                tap.ends
                and tap.deliveries
                and all(v == "delivered" for v in tap.ends[-1].values())
                and tap.ends[-1]
            ):
                break
            time.sleep(0.005)
        self.wait = (time.monotonic_ns() - start) // 1000000
        time.sleep(0.15)
        assert not tap.failures
        return capture(self.profile)


def measure(bad, pending, streamed, delay):
    assert __debug__ and sys.flags.isolated and sys.flags.dont_write_bytecode
    os.umask(0o077)
    t = Job(bad, delay, pending)
    tap = Tap()
    with probe.project() as folder:
        work = folder / "work"
        profile = folder / "profile"
        for name in ("home", "tmp", "data", "config/opencode", "state", "cache"):
            (profile / name).mkdir(parents=True)
        initial = {
            "price.txt": t.price + "\n",
            "observe.py": WATCH,
            "ticket_test.py": TEST,
            "gate.txt": "0",
            "ended.txt": "",
        }
        for k, v in initial.items():
            (work / k).write_text(v)
        with probe.Receiver(
            ("127.0.0.1", 0), Split if streamed else probe.Handler
        ) as s:
            s.actions = [t] * 6
            s.req = []
            s.codes = []
            s.work = work
            s.observe = t
            server = threading.Thread(
                target=lambda: s.serve_forever(0.025), daemon=True
            )
            server.start()
            try:
                cfg = probe.settings(s.server_port, True, "supplied")
                t.configure(cfg, work, profile)
                (profile / "config/opencode/opencode.jsonc").write_bytes(
                    probe.pack(cfg)
                )
                snapshot = tap(folder, profile, [], t)
                assert len(t.received) == len(s.req) and not s.codes
                assert (work / "ended.txt").read_text() == str(int(bad))
                assert (work / "price.txt").read_text() == initial["price.txt"]
            finally:
                s.shutdown()
                server.join()
    assert tap.passive.session == tap.session and not tap.passive.broken
    (shell,) = tap.passive.shells
    for rec in tap.deliveries:
        assert rec.shell == shell and rec.code == int(bad)
    for req in s.req:
        for msg in delivered(req):
            assert ('id="' + shell + '"') in msg and ("Exit code: 1" in msg) == bad
    for m, i in notices(snapshot):
        assert m["metadata"]["exit"] == int(bad) and m["metadata"]["shellID"] == shell
    records = tap.selected()

    def hits(name):
        return [i for i, (_, k, d) in enumerate(records) if k == "session." + name]

    start = hits("execution.started")
    success = hits("execution.succeeded")
    steps = hits("step.ended")
    stops = [i for i in steps if records[i][2]["finish"] == "stop"]
    queued = [
        i
        for i in hits("inbox.enqueued")
        if records[i][2]["item"]["type"] == "synthetic"
    ]
    ends = [e.get(shell) for e in tap.ends]
    return dict(
        pending=pending,
        streamed=streamed,
        exit=int(bad),
        delay=delay,
        timeout=t.timed_out,
        wait=t.wait,
        requests=len(s.req),
        tools=len(hits("tool.called")),
        received=sum(t.received),
        starts=len(start),
        success=len(success),
        failed=len(hits("execution.failed")) + len(hits("execution.interrupted")),
        enqueue=len(queued),
        stops=len(stops),
        idle=len(hits("idle")),
        notice=len(notices(snapshot)),
        linked=len(tap.deliveries),
        first_ready=bool(ends and ends[0] == "delivered"),
        first_pending=bool(ends and ends[0] == "launched"),
        clean=sum(x == "delivered" for x in ends),
        last_ready=bool(ends and ends[-1] == "delivered"),
        before_release=bool(pending and success and records[success[0]][0] < t.opened),
        before_step_end=bool(queued and stops and queued[0] < stops[0]),
        terminal=bool(success and stops and stops[-1] < success[-1]),
        second=bool(
            len(start) == len(success) == 2
            and queued
            and start[0] < success[0] < queued[0] < start[1] < success[1]
        ),
        gap_us=(records[success[-1]][0] - records[success[0]][0]) // 1000
        if len(success) > 1
        else None,
    )


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("expected no argument or smoke")
    for b, ms in enumerate((150, 650, 2000)):
        jobs = [
            (code, stream, late)
            for code in (0, 1)
            for stream in (False, True)
            for late in (False, True)
        ]
        if b == 1:
            jobs.reverse()
        if b == 2:
            jobs = jobs[3:] + jobs[:3]
        for code, stream, late in jobs:
            if sys.argv[1:] and not (b == 0 and code == 1 and stream):
                continue
            print(
                json.dumps(
                    measure(bool(code), late, stream, ms),
                    sort_keys=True,
                    separators=(",", ":"),
                ),
                flush=True,
            )
