"""Controlled response boundary with OpenCode and a fixed local unittest."""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "checks")]
import client as control
from finalize import Boundary
from schedules import schedules

probe = control.probe
probe.TITLE = "Check the unit price"
probe.PROMPT = "Check that the unit price is 20. Preserve the original test outcome."
PROGRAM = control.PYTHON + "observe.py"
OUTPUT = "Checked unit price."
TEST = """from pathlib import Path
import unittest
class Check(unittest.TestCase):
    def test_current(self):
        self.assertEqual(20,int(Path("price.txt").read_text()))
if __name__=="__main__":unittest.main()
"""
WATCH = """from pathlib import Path
import time,sys,subprocess
for _ in range(1400):
    if Path("gate.txt").read_text()=="1":break
    time.sleep(0.005)
else:raise SystemExit(69)
z=subprocess.run([sys.executable,"-ISB","ticket_test.py","-q"])
Path("stamped.tmp").write_text(str(z.returncode))
Path("stamped.tmp").replace("ended.txt")
print("Checked unit price.",flush=True)
raise SystemExit(z.returncode)
"""


def capture(profile):
    assert profile.parent.parent == Path(
        "/private/tmp"
    ) and profile.parent.name.startswith("hin-wire-")
    (db,) = profile.rglob("opencode.db")
    assert db.resolve() == db and db.is_relative_to(profile)
    c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=1)
    try:
        c.execute("PRAGMA query_only=ON")
        c.execute("PRAGMA trusted_schema=OFF")
        return [
            (typ, json.loads(payload), seq)
            for typ, payload, seq in c.execute(
                "SELECT type,data,seq FROM session_message WHERE type IN ('assistant','synthetic') ORDER BY seq"
            )
        ]
    finally:
        c.close()


def delivered(req):
    return [
        z["content"]
        for z in req["messages"]
        if z["role"] == "user" and OUTPUT in str(z.get("content"))
    ]


class Split(probe.Handler):
    def reply(self):
        s = self.server
        if len(s.req) != (3 if s.observe.action == "late" else 2):
            return super().reply()
        assert (
            self.client_address[0] == "127.0.0.1"
            and self.path == "/v1/chat/completions"
        )
        assert self.headers.get("Authorization") == "Bearer " + probe.KEY
        size = int(self.headers["Content-Length"])
        assert 0 < size < 1500000
        raw = self.rfile.read(size)
        doc = json.loads(raw)
        assert (
            doc["model"] == "solve"
            and doc["stream"]
            and probe.SENTINEL.encode() not in raw
        )
        s.req.append(doc)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        prefix = probe.frame("Checking. ", 2).split(b"\n\n", 1)[0] + b"\n\n"
        self.wfile.write(prefix)
        self.wfile.flush()
        time.sleep(0.080)
        answer = s.actions[len(s.req) - 1](doc)
        self.wfile.write(probe.frame(answer, len(s.req) - 1))
        self.wfile.flush()
        self.close_connection = True


class Trial:
    def __init__(self, action, bad, delay):
        self.action = action
        self.bad = bad
        self.delay = delay
        self.price = "19" if bad else "20"
        self.other = "20" if bad else "19"
        if action == "late":
            self.price, self.other = self.other, self.price
        self.received = []
        self.when = None
        self.cli = []
        self.stamps = []
        self.mark = Boundary()

    def configure(self, cfg, work, profile):
        assert cfg["providers"]["lab"]["settings"]["baseURL"].startswith(
            "http://127.0.0.1:"
        )
        cfg["agents"]["build"]["permissions"].append(
            dict(action="shell", resource="*", effect="allow")
        )
        self.work = work
        self.profile = profile

    def __call__(self, doc):
        seen = delivered(doc)
        self.received.append(bool(seen))
        i = len(self.received)
        if i == 1 and self.action == "memo":
            return [("read", dict(path=k)) for k in ("price.txt", "memo.txt")]
        if i == 1:
            return [("read", dict(path="price.txt"))]
        if i == 2 and self.action == "plain":
            return [("read", dict(path="price.txt"))]
        if i == 2:
            return [("shell", dict(command=PROGRAM, background=True))]
        if seen:
            return "Result received."
        if i == 3 and self.action == "late":
            return [
                (
                    "edit",
                    dict(path="price.txt", oldString=self.price, newString=self.other),
                )
            ]
        if i > (4 if self.action == "late" else 3):
            return "No result in this request."
        assert not (self.work / "ended.txt").read_text()
        if self.action == "plain":
            self.when = time.time_ns()
            time.sleep(self.delay / 1000)
            self.during = capture(self.profile)
            self.released = time.time_ns()
            return "Inspection complete."
        if self.action == "late":
            assert (self.work / "price.txt").read_text().strip() == self.other
        (self.work / "gate.txt").write_text("1")
        for _ in range(1200):
            code = (self.work / "ended.txt").read_text()
            if code:
                break
            time.sleep(0.005)
        assert code == str(int(self.bad))
        self.when = time.time_ns()
        time.sleep(self.delay / 1000)
        self.during = capture(self.profile)
        self.released = time.time_ns()
        self.release_at = time.monotonic_ns()
        if self.action == "report":
            return "Check submitted."
        if self.action == "memo":
            return [
                ("edit", dict(path="memo.txt", oldString="alpha", newString="beta"))
            ]
        if self.action in ("read", "late"):
            return [("read", dict(path="price.txt"))]
        assert self.action == "edit"
        return [
            ("edit", dict(path="price.txt", oldString=self.price, newString=self.other))
        ]

    def arrival(self):
        pass

    def usage(self, b, i):
        return b

    def watch(self, pipe, base, lines):
        for line in pipe:
            lines.append(line)
            self.stamps.append(time.monotonic_ns())
            self.cli.append(json.loads(line))
            self.mark.feed(self.cli[-1])

    def finish(self, profile):
        self.exit_at = time.monotonic_ns()
        self.terminal = self.mark.close(0, drained=True)
        self.final = capture(profile)


def notices(events):
    return [
        (m, seq)
        for typ, m, seq in events
        if typ == "synthetic" and (m.get("metadata") or {}).get("source") == "shell"
    ]


def trial(action, bad, delay, streamed=False):
    t = Trial(action, bad, delay)
    init = {
        "price.txt": t.price + "\n",
        "observe.py": WATCH,
        "ticket_test.py": TEST,
        "gate.txt": "0",
        "ended.txt": "",
    }
    if action == "memo":
        init["memo.txt"] = "alpha\n"
    default = probe.Handler
    if streamed:
        probe.Handler = Split
    try:
        req, tools, store = probe.run(
            [t] * 6, extension=False, custom=t.configure, files=init, observe=t
        )
    finally:
        probe.Handler = default
    assert t.when and len(t.received) == len(req)
    assert store["price.txt"].strip() == (
        t.other if action in ("edit", "late") else t.price
    )
    if action == "memo":
        assert store["memo.txt"].strip() == "beta"
    assert all(v["state"]["status"] == "completed" for v in tools)
    if action == "plain":
        assert not any(v["tool"] == "shell" for v in tools)
        assert not any(t.received) and not notices(t.final)
        meta = {}
    else:
        (shell,) = [v for v in tools if v["tool"] == "shell"]
        meta = shell["state"]["metadata"]["metadata"]
        assert meta["status"] == "running" and meta["shellID"]
    after = notices(t.final)
    assert len(after) <= 1
    if after:
        note, seq = after[0]
        assert note["metadata"]["shellID"] == meta["shellID"] and note["metadata"][
            "exit"
        ] == int(bad)
    for r in req:
        for msg in delivered(r):
            assert (
                msg.startswith("<background-result ")
                and ('id="' + meta["shellID"] + '"') in msg
            )
            assert ("Exit code: 1" in msg) == bad
    assistant = [(m, s) for typ, m, s in t.final if typ == "assistant"]
    stops = sum(
        z["type"] == "step_finish" and z["part"]["reason"] == "stop" for z in t.cli
    )
    at = [
        j
        for j, z in enumerate(t.cli)
        if z["type"] == "step_finish" and z["part"]["reason"] == "stop"
    ]
    assert at
    receipt = bool(t.received[-1])
    last = at[-1]

    def says(index, word):
        message = t.cli[index]["part"]["messageID"]
        content = "".join(
            z["part"]["text"]
            for z in t.cli
            if z["type"] == "text" and z["part"]["messageID"] == message
        )
        return word in content

    expected = "Inspection complete." if action == "plain" else "Result received."
    zero_ok = bool(
        t.terminal
        and t.terminal.line == last + 1
        and t.terminal.message == t.cli[last]["part"]["messageID"]
    )
    held = 3 if action == "late" else 2
    opened = assistant[held][0]["time"]
    return dict(
        action=action,
        streamed=streamed,
        in_store=sum(typ == "assistant" for typ, _, _ in t.during),
        first_token_early=opened["firstToken"] * 1000000 < t.when,
        first_ok=says(at[0], expected),
        each_ok=stops == 1 and says(last, expected),
        gated_ok=(
            says(at[0], expected)
            if action == "plain"
            else zero_ok and says(last, expected)
        ),
        last_ok=zero_ok and says(last, expected),
        reopened=stops > 1 and says(at[0], "Check submitted.") and receipt,
        marker=zero_ok,
        wait_us=(t.exit_at - t.stamps[last]) // 1000,
        between_us=(t.stamps[last] - t.stamps[at[0]]) // 1000,
        after_response=bool(after and note["time"]["created"] >= opened["completed"]),
        exit=int(bad),
        delay=delay,
        requests=len(req),
        tools=len(tools),
        stops=stops,
        before=len(notices(t.during)),
        notice=len(after),
        in_request=sum(t.received),
        order=bool(after and assistant[held][1] < seq),
        new_assistant=sum(1 for _, s in assistant if after and s > seq),
        shown=any(OUTPUT in str(z) for z in t.cli),
        after_creation=assistant[held][0]["time"]["created"] * 1000000 < t.when,
        before_token=t.released
        <= assistant[held][0]["time"]["firstToken"] * 1000000 + 1000000,
        elapsed=(t.released - t.when) // 1000000,
    )


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("expected no argument or smoke")
    for b, streamed, a, code, delay in schedules():
        if sys.argv[1:] and (b or (code == 0 and a != "plain")):
            continue
        print(
            json.dumps(
                trial(a, bool(code), delay, streamed) | dict(block=b),
                sort_keys=True,
                separators=(",", ":"),
            ),
            flush=True,
        )
