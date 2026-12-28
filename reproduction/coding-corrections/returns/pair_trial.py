"""Two independent, labelled tests on a disposable OpenCode installation."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from client_trial import control
from host_trial import HOST, capture, cleanup, notices, options, probe
from schedules import long_plan, short_plan

QUESTION = "Run the unit and pack tests once each. Report both results including any failure. Wait for both results before finishing."
ACK = "Tests submitted."
NAMES = ("unit", "pack")
TEST = """import unittest,sys
from pathlib import Path
name=sys.argv.pop(1)
class Check(unittest.TestCase):
    def test_value(self):
        self.assertEqual(20,int(Path(name+".txt").read_text()))
if __name__=="__main__":unittest.main()
"""
JOB = """from pathlib import Path
import time,subprocess,sys
n=sys.argv[1]
def mark(label,val):
    x=Path(n+".tmp")
    x.write_text(str(val))
    x.replace(n+"."+label)
mark("start",time.monotonic_ns())
time.sleep(int(Path(n+".ms").read_text())/1000)
end=subprocess.run([sys.executable,"-ISB","test.py",n,"-q"])
mark("exit",end.returncode)
mark("end",time.monotonic_ns())
print("Fixture exit for "+n+" = "+str(end.returncode),flush=True)
raise SystemExit(end.returncode)
"""


def answer(results):
    return " / ".join(k + (" failed" if results[k] else " passed") for k in NAMES) + "."


def read(work, k, what):
    path = work / (k + "." + what)
    return int(path.read_text()) if path.exists() else None


def evidence(doc):
    visible = {}
    for part in doc["messages"]:
        if part["role"] not in ("user", "tool"):
            continue
        s = str(part.get("content"))
        for name in NAMES:
            for code in (0, 1):
                if f"Fixture exit for {name} = {code}" in s:
                    assert name not in visible
                    visible[name] = code
    return visible


def arguments(name, mode):
    a = dict(command=control.PYTHON + "check.py " + name)
    if mode == "short":
        a.update(background=False, timeout=500)
    if mode == "wide":
        a.update(background=False, timeout=150000)
    if mode == "async":
        a.update(background=True)
    return "shell", a


class Lab(probe.Handler):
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
        assert probe.SENTINEL.encode() not in raw
        doc = json.loads(raw)
        assert doc["stream"]
        if doc["model"] == "title":
            s.titles += 1
            assert s.titles <= 2
            reply = "Unit and pack results"
            i = 0
        else:
            assert doc["model"] == "solve" and QUESTION.encode() in raw
            i = len(s.observations)
            assert i < 6
            seen = evidence(doc)
            assert all(read(s.work, k, "exit") == v for k, v in seen.items())
            assert set(seen).issubset(s.order)
            s.observations.append((time.monotonic_ns(), len(seen), len(raw)))
            if i == 0:
                props = next(
                    t["function"]["parameters"]["properties"]
                    for t in doc["tools"]
                    if t["function"]["name"] == "shell"
                )
                assert (
                    "120000" in props["timeout"]["description"]
                    and "600000" in props["timeout"]["description"]
                )
                reply = [("read", dict(path="plan.txt"))]
            elif i == 1:
                reply = [
                    arguments(k, s.mode)
                    for k in (s.order[:1] if s.mode == "serial" else s.order)
                ]
            elif s.mode == "serial" and i == 2:
                assert list(seen) == s.order[:1]
                reply = [arguments(s.order[1], s.mode)]
            elif len(seen) == 2:
                reply = answer(seen)
            else:
                reply = ACK
        body = probe.frame(reply, i)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()


def receipt(profile):
    (db,) = profile.rglob("opencode.db")
    assert db.resolve() == db and db.is_relative_to(profile)
    c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=1)
    try:
        c.execute("PRAGMA query_only=ON")
        c.execute("PRAGMA trusted_schema=OFF")
        items = {}
        for (data,) in c.execute("SELECT data FROM session_part WHERE type='tool'"):
            state = json.loads(data).get("state") or {}
            command = (state.get("input") or {}).get("command")
            if not command:
                continue
            k = next(
                k for k in NAMES if command == arguments(k, "default")[1]["command"]
            )
            assert k not in items
            meta = state.get("metadata") or {}
            items[k] = (
                "running"
                if meta.get("status") == "running" and meta.get("shellID")
                else meta.get("exit")
            )
        return [items.get(k) for k in NAMES]
    finally:
        c.close()


def measure(mode, code, hold, reverse, client):
    assert __debug__ and sys.flags.isolated and sys.dont_write_bytecode
    assert mode in ("serial", "default", "wide", "short", "async")
    assert client in ("caelum", "native") and code in (0, 1)
    assert 250 <= hold <= 124000
    host = shutil.which("caelum")
    assert (
        host
        and Path(host).is_absolute()
        and probe.digest(Path(host).read_bytes()) == HOST
    )
    assert (
        Path(shutil.which("opencode")).resolve()
        == Path(
            shutil.which("opencode", path="/usr/bin:/bin:/opt/homebrew/bin")
        ).resolve()
    )
    os.umask(0o077)
    with probe.project() as folder:
        profile = folder / "profile"
        for item in ("home", "tmp", "data", "config/opencode", "state", "cache"):
            (profile / item).mkdir(parents=True)
        work = folder / "work"
        expected = dict(unit=1 - code, pack=code)
        files = {
            "plan.txt": "Unit and pack are independent. Both are required.\n",
            "test.py": TEST,
            "check.py": JOB,
        }
        for k in NAMES:
            files[k + ".txt"] = "19\n" if expected[k] else "20\n"
            files[k + ".ms"] = str(250 if k == "unit" else hold)
        for k, v in files.items():
            (work / k).write_text(v)
        with probe.Receiver(("127.0.0.1", 0), Lab) as s:
            s.codes = []
            s.work = work
            s.mode = mode
            s.order = list(reversed(NAMES)) if reverse else list(NAMES)
            s.titles = 0
            s.observations = []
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
                    QUESTION,
                    "--standalone",
                ]
                caller = cmd[:-1] + [host, "--provider", "opencode", "run", QUESTION]
                start = time.monotonic_ns()
                cli = subprocess.Popen(
                    native if client == "native" else caller,
                    stdin=subprocess.DEVNULL,
                    **opts,
                )
                try:
                    output, log = cli.communicate(timeout=hold / 1000 + 20)
                    end = time.monotonic_ns()
                    done = [read(work, k, "exit") for k in NAMES]
                    begins = [read(work, k, "start") for k in NAMES]
                    ends = [read(work, k, "end") for k in NAMES]
                    if client == "native":
                        events = [
                            json.loads(line) for line in output.splitlines() if line
                        ]
                        output = "".join(
                            e["part"]["text"] for e in events if e["type"] == "text"
                        ).encode()
                finally:
                    cleanup(cli)
                if cli.returncode or s.codes:
                    raise RuntimeError((cli.returncode, s.codes, len(s.observations)))
                assert mode == "async" or all(x is not None for x in begins)
                assert all(v in (None, expected[k]) for k, v in zip(NAMES, done))
                assert all((work / k).read_text() == v for k, v in files.items())
                saved = capture(profile)
                reports = [answer(dict(unit=a, pack=b)) for a in (0, 1) for b in (0, 1)]
                times, coverage, sizes = zip(*s.observations)
                return dict(
                    mode=mode,
                    slow_exit=code,
                    hold=hold,
                    reverse=reverse,
                    client=client,
                    host_exit=cli.returncode,
                    titles=s.titles,
                    requests=len(coverage),
                    coverage=list(coverage),
                    shown=output.count(answer(expected).encode()) == 1,
                    wrong=any(
                        z != answer(expected) and z.encode() in output for z in reports
                    ),
                    acknowledged=ACK.encode() in output,
                    exits=done,
                    receipts=receipt(profile),
                    overlap_us=(
                        min(x if x is not None else end for x in ends) - max(begins)
                    )
                    // 1000
                    if all(begins)
                    else None,
                    starts_us=[
                        (x - start) // 1000 if x is not None else None for x in begins
                    ],
                    ends_us=[
                        (x - start) // 1000 if x is not None else None for x in ends
                    ],
                    first_return_us=(times[2] - times[1]) // 1000,
                    task_us=(times[-1] - times[0]) // 1000,
                    total_us=(end - start) // 1000,
                    notices=len(notices(saved)),
                    task_bytes=sum(sizes),
                )
            finally:
                s.shutdown()
                thread.join()


if __name__ == "__main__":
    if sys.argv[1:] == ["long"]:
        plan = long_plan()
    elif sys.argv[1:] == ["short"]:
        plan = short_plan()
    elif sys.argv[1:] == ["smoke"]:
        plan = list(short_plan())[:6]
    else:
        raise SystemExit("expected short, long or smoke")
    for item in plan:
        print(
            json.dumps(measure(*item), sort_keys=True, separators=(",", ":")),
            flush=True,
        )
