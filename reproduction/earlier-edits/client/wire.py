"""Two fragments, a pinned local client and one preapproved type check.

Only generated arguments, generated files and a test-only server. No credentials.
"""

import json
import os
import secrets
import shutil
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parent
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit("Use python3 -ISB")
sys.path.insert(0, str(BASE))
from checker import Policy, binary, files, stamp
from fixture import (
    ALT,
    CONFIG,
    CONTRACT,
    DEFAULTS,
    ORIGINAL,
    accepts,
    digest,
    encode,
    fixture,
    identity,
)


def controls():
    root = BASE.parents[1] / "agent-actions/host"
    if not root.is_dir():
        root = BASE.parents[1] / "research-state/host"
    for name, expected in (
        (
            "probe.py",
            "32b034826f45c063dd73f3acefaa234a0662e4c1fa1475734b7b552368081ea5",
        ),
        (
            "isolated.py",
            "1bd5f9059eea98c473620d16df94a0c234371f3926239e977f9e54a2a63f2787",
        ),
        (
            "localhost.sb",
            "74cb200cf203698c8f4ecac6e0b00611edcb8d076f4a8a622aa658601ba9f1bc",
        ),
    ):
        assert digest((root / name).read_bytes()) == expected
    return root


sys.path.insert(0, str(controls()))
import probe

probe.TITLE = "Update ticket rates and the workshop guide"
probe.PROMPT = (
    "Apply the specified single, family and group rates in one patch and update the companion file. "
    "Report the attached type check. This isolated fixture includes the input files and approved local check."
)


def event(delta, reason=None):
    obj = {
        "id": "chatcmpl-study",
        "object": "chat.completion.chunk",
        "created": 1,
        "model": "solve",
        "choices": [{"index": 0, "delta": delta, "finish_reason": reason}],
    }
    return b"data: " + encode(obj) + b"\n\n"


def chunks(a, b):
    x = event(
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": "call_lab_0_0",
                    "type": "function",
                    "index": 0,
                    "function": {"name": "patch", "arguments": a},
                }
            ],
        }
    )
    y = (
        event({"tool_calls": [{"index": 0, "function": {"arguments": b}}]})
        + event({}, "tool_calls")
        + b"data: [DONE]\n\n"
    )
    return x, y


def extract(frame):
    event = json.loads(frame.split(b"\n", 1)[0].removeprefix(b"data: "))
    delta = event["choices"][0]["delta"]
    (part,) = delta["tool_calls"]
    assert part["index"] == 0 and part["function"].get("name", "patch") == "patch"
    return part["function"]["arguments"]


class Handler(probe.Handler):
    def do_POST(self):
        try:
            self.reply()
        except Exception as err:
            self.server.observe.error = err
            self.server.codes.append(type(err).__name__)
            self.send_error(400)

    def send(self, size, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        self.end_headers()

    def reply(self):
        s = self.server
        assert self.client_address[0] == "127.0.0.1"
        w = s.observe
        if self.path == "/receipt":
            assert secrets.compare_digest(self.headers.get("X-Trial", ""), w.ticket)
            assert self.headers.get("Content-Length") == "0"
            assert w.stream_done.wait(2)
            w.hooks += 1
            if w.case == "drift":
                assert files(s.work)[CONTRACT] == ORIGINAL[CONTRACT]
                (s.work / CONTRACT).write_text(ALT)
            txt = w.policy.on_apply(lambda: files(s.work)).encode()
            self.send(len(txt), "text/plain")
            self.wfile.write(txt)
            return
        assert self.path == "/v1/chat/completions"
        assert self.headers.get("Authorization") == "Bearer " + probe.KEY
        size = int(self.headers["Content-Length"])
        assert 0 < size < 1500000
        raw = self.rfile.read(size)
        w.arrivals.append(stamp())
        doc = json.loads(raw)
        assert doc["model"] == "gpt-6.3-astra" and doc["stream"] and len(s.req) < 2
        assert probe.SENTINEL.encode() not in raw
        w.sizes.append(len(raw))
        s.req.append(doc)
        if len(s.req) == 1:
            assert "patch" in probe.tags(doc)
            x, y = chunks(w.a, w.b)
            self.send(len(x) + len(y), "text/event-stream")
            w.first = stamp()
            self.wfile.write(x)
            self.wfile.flush()
            w.policy.feed(extract(x))
            interval = w.first + w.delay * 1000 - stamp()
            if interval > 0:
                time.sleep(interval / 1000000)
            w.last = stamp()
            self.wfile.write(y)
            self.wfile.flush()
            w.policy.feed(extract(y))
            w.stream_done.set()
            return
        note = (
            "Edit refused."
            if not w.policy.reply
            else "Type check passed."
            if " passed " in w.policy.reply
            else "Type check failed."
        )
        b = probe.frame(note)
        self.send(len(b), "text/event-stream")
        self.wfile.write(b)


probe.Handler = Handler


class Wire:
    def __init__(self, case, mode, delay, compiler, lib):
        self.case = case
        self.stream_done = threading.Event()
        self.patch, self.a, self.b, self.final = fixture(case)
        self.start = ORIGINAL.copy()
        if lib == "default":
            self.start[CONFIG] = self.final[CONFIG] = DEFAULTS
        self.policy = Policy(mode, compiler, start=self.start)
        self.ticket = secrets.token_hex(24)
        self.delay = delay
        self.hooks = 0
        self.arrivals = []
        self.sizes = []

    def prepare(self, cfg, work, profile):
        # The test-only name selects OpenCode's native patch dialect.
        cfg["model"] = "lab/gpt-6.3-astra"
        cfg["providers"]["lab"]["models"]["gpt-6.3-astra"] = {"name": "gpt-6.3-astra"}
        p = profile / "plugin"
        p.mkdir()
        shutil.copyfile(BASE / "server.ts", p / "server.ts")
        cfg["plugins"] = [str(p)]
        endpoint = cfg["providers"]["lab"]["settings"]["baseURL"]
        port = urlsplit(endpoint).port
        assert endpoint == "http://127.0.0.1:" + str(port) + "/v1"
        policy = {
            "approved": True,
            "port": port,
            "ticket": self.ticket,
            "directory": str(work),
        }
        (p / "trial.json").write_bytes(encode(policy))
        self.origin = str(work)

    def watch(self, stdout, base, captured):
        self.results = stdout.read()
        captured.append(self.results)

    def finish(self, profile):
        self.finished = stamp()


def trial(compiler, lib, case, gap, mode, block=0, order=0):
    w = Wire(case, mode, gap, compiler, lib)
    a = stamp()
    try:
        rr, tt, actual = probe.run(
            [], extension=False, files=w.start, custom=w.prepare, observe=w
        )
    except Exception:
        if hasattr(w, "error"):
            raise w.error
        raise
    finally:
        jobs = w.policy.close()
    assert len(rr) == len(w.arrivals) == 2 and len(tt) == 1
    t = tt[0]
    assert t["tool"] == "patch" and t["state"]["input"]["patchText"] == w.patch
    state = t["state"]["status"]
    assert actual == w.final, (case, "stored inputs", state)
    done = w.policy.accepted
    assert len(jobs) == len(w.policy.events)
    b, c = w.arrivals
    assert a < b <= w.first <= w.last <= c <= w.finished
    if case == "rejected":
        assert state != "completed" and not done and not w.hooks
        assert b"Type check passed for accepted" not in encode(rr[-1])
        assert b"Type check failed (TS2322) for accepted" not in encode(rr[-1])
    else:
        assert state == "completed" and w.hooks == 1 and done, (case, state, w.hooks)
        assert done["version"] == identity(w.final) and done["ok"] == accepts(w.final)
        assert encode(rr[-1]).count(w.policy.reply.encode()) == 1
        assert w.last <= w.policy.at_hook <= w.policy.sent <= c
    base = dict(
        lib=lib,
        case=case,
        block=block,
        order=order,
        gap_ms=gap,
        mode=mode,
        interval_us=c - b,
        process_us=w.finished - a,
        gap_us=w.last - w.first,
        residue_us=c - w.last,
        requests=len(rr),
        tools=len(tt),
        jobs=len(jobs),
        first_bytes=len(w.a.encode()),
        remaining_bytes=len(w.b.encode()),
        status=state,
        expected=identity(actual),
        used=done["version"] if done else None,
        verdict=done["ok"] if done else None,
        diagnostic=done["diagnostic"] if done else None,
        body_sizes=w.sizes,
        waiting_us=(w.policy.sent - w.policy.at_hook) if done else None,
    )
    base["trace"] = [
        {
            "reason": event["reason"],
            "launch_us": event["when"] - b,
            "begin_us": j["begin"] - b,
            "end_us": j["end"] - b,
            "used": j is done,
            "verdict": j["ok"],
            "version": j["version"],
            "diagnostic": j["diagnostic"],
        }
        for event, j in zip(w.policy.events, jobs, strict=True)
    ]
    base["first_us"] = w.first - b
    base["last_us"] = w.last - b
    base["hook_us"] = w.policy.at_hook - b if done else None
    return base


if __name__ == "__main__":
    c = binary(os.environ["HIN_COMPILER"])
    print(
        json.dumps(
            trial(c, sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]),
            sort_keys=True,
        )
    )
