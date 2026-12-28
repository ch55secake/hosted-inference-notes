"""Local Responses exercise using OpenCode with an inert, sandboxed profile."""

import json
import sqlite3
import sys
import time
from pathlib import Path

if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit("Use python3 -ISB")
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "client")]
from frames import CASES, END, START, TEXT, UPDATE, WITH_TOOL, C, F, stimulus, wire
from observer import Hint
from wire import probe

probe.TITLE = "Check the workshop ticket rate"
probe.PROMPT = (
    "Change the ticket rate from 19 to 20. Give a concise report on the change."
)


def now():
    return time.monotonic_ns() // 1000


def sample(profile):
    # An explicit temporary profile from probe.project(), never a user path.
    assert profile.parent.parent == Path(
        "/private/tmp"
    ) and profile.parent.name.startswith("hin-wire-")
    files = list(profile.rglob("opencode.db"))
    assert len(files) == 1
    db = files[0]
    assert db.resolve() == db and db.is_relative_to(profile)
    c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=1)
    try:
        c.execute("PRAGMA query_only=ON")
        c.execute("PRAGMA trusted_schema=OFF")
        parts = c.execute("""SELECT length(json_extract(data,'$.text')),json_extract(data,'$.native.phase')
                        FROM session_part WHERE type='text'""")
        opts = [p for n, p in parts if n == len(TEXT)]
        if not opts:
            return -1
        assert len(opts) == 1
        return {F: 1, C: 2, None: 0}[opts[0]]
    finally:
        c.close()


def phase(p):
    return {F: 1, C: 2, None: 0}[p]


class Receiver(probe.Handler):
    def do_POST(self):
        try:
            self.reply()
        except Exception as e:
            self.server.observe.error = e
            self.server.codes.append(type(e).__name__)
            self.send_error(400)

    def reply(self):
        s = self.server
        o = s.observe
        assert self.client_address[0] == "127.0.0.1" and self.path == "/v1/responses"
        assert self.headers.get("Authorization") == "Bearer " + probe.KEY
        size = int(self.headers["Content-Length"])
        assert 0 < size < 1500000
        body = self.rfile.read(size)
        assert probe.SENTINEL.encode() not in body
        data = json.loads(body)
        seq = len(s.req)
        assert data["model"] == "gpt-6.3-astra" and data["stream"] and seq <= 2
        assert "patch" in {d.get("name") for d in data.get("tools", [])}
        # Compare bytes, masking only independently generated trial paths
        # and the prompt cache key for the disposable session.
        masked = body.replace(str(s.work.parent).encode(), b"<test-directory>")
        key = data.get("prompt_cache_key")
        if key is not None:
            assert (
                isinstance(key, str)
                and 4 <= len(key) <= 160
                and masked.count(key.encode()) == 1
            )
            masked = masked.replace(key.encode(), b"<cache-key>")
        o.bodies.append(masked)
        s.req.append(data)
        if seq == 2:
            replies = [d for d in data["input"] if d.get("role") == "assistant"]
            assert len(replies) == 1 and TEXT.encode() in probe.pack(replies)
            o.forward = phase(replies[0].get("phase"))
        frames = stimulus(o.kind, seq)
        chunks = list(map(wire, frames))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(sum(map(len, chunks))))
        self.end_headers()
        for i, payload in enumerate(chunks):
            if seq == 1:
                o.sent.append(now())
            self.wfile.write(payload)
            self.wfile.flush()
            if seq != 1:
                continue
            if o.on:
                for line in payload.splitlines():
                    if line.startswith(b"data: "):
                        signal = o.hint.feed(json.loads(line[6:]))
                        if signal:
                            o.signals.append((i, signal, now()))
            if o.slow and i < 4:
                time.sleep(0.05 if i == 0 else 0.15)
                o.points.append(sample(o.profile))


probe.Handler = Receiver


class Trial:
    def __init__(self, kind, on, slow):
        self.kind, self.on, self.slow = kind, on, slow
        self.hint = Hint()
        self.bodies = []
        self.forward = -1
        self.points = []
        self.sent = []
        self.signals = []
        self.texts = []
        self.cli = []
        self.stops = []
        self.error = None

    def prepare(self, cfg, work, profile):
        cfg["model"] = "lab/gpt-6.3-astra"
        x = cfg["providers"]["lab"]
        assert x["settings"]["baseURL"].startswith("http://127.0.0.1:")
        x["models"]["gpt-6.3-astra"] = {"name": "gpt-6.3-astra"}
        x["package"] = "@opencode/ai/providers/openai"
        self.profile = profile

    def watch(self, stdout, base, captured):
        for line in stdout:
            mark = now()
            captured.append(line)
            record = json.loads(line)
            assert record.get("type") not in ("retry", "error")
            p = record.get("part", {})
            if record["type"] == "text":
                self.texts.append(p["text"])
                if p["text"] == TEXT:
                    self.cli.append((mark, phase((p.get("native") or {}).get("phase"))))
            if record["type"] == "step_finish":
                self.stops.append((mark, p["reason"]))

    def finish(self, profile):
        self.final = sample(profile)
        assert len(self.cli) == 1 and len(self.stops) == len(self.bodies)
        if self.on:
            self.close = self.hint.close(self.stops[1][1] == "stop")
        else:
            self.close = None


def trial(kind, on, slow):
    o = Trial(kind, on, slow)
    try:
        req, tools, files = probe.run(
            [], extension=False, files=START, custom=o.prepare, observe=o
        )
    except Exception:
        if o.error:
            raise o.error
        raise
    assert len(req) == (3 if kind in WITH_TOOL else 2) and len(o.sent) == 5
    assert files == END
    assert [t["tool"] for t in tools] == (
        ["patch", "read"] if kind in WITH_TOOL else ["patch"]
    )
    assert all(t["state"]["status"] == "completed" for t in tools)
    assert o.texts == ([UPDATE] if kind == "transition" else []) + [TEXT] + (
        ["Done."] if kind in WITH_TOOL else []
    )
    origin = o.sent[0]
    clock = lambda n: n - origin
    result = dict(
        kind=kind,
        on=on,
        slow=slow,
        requests=len(req),
        tools=len(tools),
        sent=list(map(clock, o.sent)),
        points=o.points,
        stored=o.final,
        forward=o.forward,
        cli_phase=o.cli[0][1],
        cli=clock(o.cli[0][0]),
        step=clock(o.stops[1][0]),
        stop=o.stops[1][1] == "stop",
        signals=[(i, name, clock(t)) for i, name, t in o.signals],
        close=o.close,
    )
    return result, o.bodies


def plan():
    for block in range(3):
        order = list(CASES)
        order = order[3 * block :] + order[: 3 * block]
        for j, k in enumerate(order + ["early"]):
            yield block, k, j < len(order), bool((j + block) % 2)


def pair(block, k, slow, lead):
    a, x = trial(k, lead, slow)
    b, y = trial(k, not lead, slow)
    assert x == y
    for q in (a, b):
        q.update(block=block, position=int(q is b), paired=True)
    return a, b


if __name__ == "__main__":
    assert sys.argv[1:] in ([], ["smoke"])
    for spec in plan():
        if sys.argv[1:] and (spec[0] != 0 or spec[1] not in ("early", "false_end")):
            continue
        for rec in pair(*spec):
            print(json.dumps(rec, sort_keys=True, separators=(",", ":")), flush=True)
