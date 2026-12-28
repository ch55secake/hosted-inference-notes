"""Distinguish the end of an invocation from future activity on a retained server."""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from client_trial import OUTPUT, TEST, WATCH, Split, Trial, delivered, notices
from server_trial import Tap, probe


class Later(Trial):
    def __init__(self, bad, delay):
        super().__init__("report", bad, delay)
        self.closed = threading.Event()
        self.errors = []
        self.released_after = None
        self.worker = None
        self.quiet_ms = 0

    def open_gate(self):
        try:
            self.released_after = self.closed.wait(self.delay / 1000)
            if self.released_after:
                time.sleep(0.100)
            self.released = time.monotonic_ns()
            (self.work / "gate.txt").write_text("1")
        except Exception as exc:
            self.errors.append(type(exc).__name__)

    def __call__(self, doc):
        if len(self.received) != 2:
            return super().__call__(doc)
        assert not delivered(doc) and not (self.work / "ended.txt").read_text()
        self.received.append(False)
        self.worker = threading.Thread(target=self.open_gate)
        self.worker.start()
        return "Check submitted."

    def after_process(self, tap):
        self.closed.set()
        self.worker.join(4)
        assert not self.worker.is_alive() and not self.errors
        start = time.monotonic_ns()
        for _ in range(400):
            if (
                sum(
                    1
                    for t, k, d in tap.selected()
                    if k == "session.execution.succeeded"
                )
                > 1
            ):
                break
            time.sleep(0.005)
        self.quiet_ms = (time.monotonic_ns() - start) // 1000000


def measure(bad, delay, streamed):
    t = Later(bad, delay)
    tap = Tap()
    init = {
        "price.txt": t.price + "\n",
        "observe.py": WATCH,
        "ticket_test.py": TEST,
        "gate.txt": "0",
        "ended.txt": "",
    }
    with (
        patch.object(probe, "isolated", tap),
        patch.object(probe, "Handler", Split if streamed else probe.Handler),
    ):
        req, tools, store = probe.run(
            [t] * 6, extension=False, custom=t.configure, files=init, observe=t
        )
    assert not t.errors and t.released_after is not None
    (shell,) = [v for v in tools if v["tool"] == "shell"]
    meta = shell["state"]["metadata"]["metadata"]
    assert meta["status"] == "running" and meta["shellID"]
    records = tap.selected()
    success = [
        i
        for i, (stamp, k, d) in enumerate(records)
        if k == "session.execution.succeeded"
    ]
    start = [
        i for i, (_, k, d) in enumerate(records) if k == "session.execution.started"
    ]
    enqueued = [
        i
        for i, (_, k, d) in enumerate(records)
        if k == "session.inbox.enqueued" and d["item"]["type"] == "synthetic"
    ]
    for i in enqueued:
        m = records[i][-1]["item"]["payload"]["metadata"]
        assert m["shellID"] == meta["shellID"]
    for r in tap.deliveries:
        assert r.shell == meta["shellID"] and r.code == int(bad)
    for p in req:
        for body in delivered(p):
            assert ('id="' + meta["shellID"] + '"') in body and (
                "Exit code: 1" in body
            ) == bad
    return dict(
        exit=int(bad),
        delay=delay,
        streamed=streamed,
        release_after_exit=t.released_after,
        wait=t.quiet_ms,
        issued=store["gate.txt"] == "1",
        completed=store["ended.txt"] == str(int(bad)),
        requests=len(req),
        tools=len(tools),
        later_requests=sum(t.received),
        cli_result=any(OUTPUT in str(v) for v in t.cli),
        stops=sum(
            v["type"] == "step_finish" and v["part"]["reason"] == "stop" for v in t.cli
        ),
        succeeded=len(success),
        starts=len(start),
        idle=sum(k == "session.idle" for _, k, _ in records),
        enqueued=len(enqueued),
        linked=len(tap.deliveries),
        notice=len(notices(t.final)),
        ordered=bool(
            len(success) == len(start) == 2
            and len(enqueued) == 1
            and start[0] < success[0] < enqueued[0] < start[1] < success[1]
        ),
        marked=bool(t.terminal and t.terminal.line == len(t.cli)),
        saw_verdict=any(
            v["type"] == "text" and "Result received." in v["part"]["text"]
            for v in t.cli
        ),
        waits=sum(v["type"] == "background_wait" for v in t.cli),
        first_before_release=bool(success and records[success[0]][0] < t.released),
        gap_us=(records[success[-1]][0] - records[success[0]][0]) // 1000
        if len(success) > 1
        else None,
        first_before_exit=bool(success and records[success[0]][0] < tap.end),
        cli_before_release=tap.end < t.released,
        continued_after_exit=bool(len(success) > 1 and tap.end < records[start[1]][0]),
    )


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("expected no argument or smoke")
    for ms in (150, 650, 2000):
        for code in (0, 1):
            for stream in (False, True):
                if sys.argv[1:] and not (ms == 150 and code == 1):
                    continue
                print(
                    json.dumps(
                        measure(bool(code), ms, stream),
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                    flush=True,
                )
