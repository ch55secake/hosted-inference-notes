"""Observe the event stream of a fresh authenticated localhost server."""

from __future__ import annotations

import base64
import http.client
import json
import os
import re
import secrets
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from client_trial import probe, trial
from inbox import Order
from schedules import managed


def options(folder, base):
    assert folder.parent == Path("/private/tmp") and folder.name.startswith("hin-wire-")
    assert folder.resolve() == folder and base == folder / "profile"
    env = dict(
        PATH="/usr/bin:/bin:/opt/homebrew/bin",
        HOME=str(base / "home"),
        TMPDIR=str(base / "tmp"),
        XDG_CONFIG_HOME=str(base / "config"),
        XDG_DATA_HOME=str(base / "data"),
        XDG_STATE_HOME=str(base / "state"),
        XDG_CACHE_HOME=str(base / "cache"),
        OPENCODE_DISABLE_MODELS_FETCH="true",
        OPENCODE_DISABLE_AUTOUPDATE="true",
        OPENCODE_DISABLE_LSP_DOWNLOAD="true",
        OPENCODE_DISABLE_CLAUDE_CODE="1",
        DO_NOT_TRACK="1",
        NO_COLOR="1",
        HIN_LAB_KEY=probe.KEY,
        OPENCODE_PASSWORD=secrets.token_urlsafe(32),
    )
    oc = shutil.which("opencode")
    assert (
        oc
        and Path(oc).is_absolute()
        and probe.digest(Path(oc).read_bytes()) == probe.BIN
    )
    sb = Path(probe.__file__).resolve().with_name("localhost.sb")
    cmd = [
        "/usr/bin/sandbox-exec",
        "-DUSERHOME=" + str(Path.home()),
        "-DTRIAL=" + str(folder),
        "-f",
        str(sb),
        oc,
    ]
    return cmd, dict(
        cwd=folder / "work",
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )


def cleanup(proc):
    if proc and proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=4)


class Tap:
    def __init__(self):
        self.records = []
        self.ready = threading.Event()
        self.closing = threading.Event()
        self.failures = []
        self.passive = None
        self.deliveries = []
        self.ends = []

    def read(self, stream):
        try:
            pending = []
            while True:
                line = stream.readline(2_000_000)
                if not line:
                    break
                assert line.endswith(b"\n")
                line = line.rstrip(b"\r\n")
                if line.startswith(b"data:"):
                    pending.append(line[5:].lstrip())
                elif not line and pending:
                    evt = json.loads(b"\n".join(pending))
                    self.records.append((time.monotonic_ns(), evt))
                    data = evt.get("data") or {}
                    if evt["type"] == "session.created":
                        assert self.passive is None
                        self.passive = Order(data["sessionID"])
                    if self.passive:
                        x = self.passive.feed(evt["type"], data)
                        if x:
                            self.deliveries.append(x)
                        if (
                            evt["type"] == "session.execution.succeeded"
                            and data.get("sessionID") == self.passive.session
                        ):
                            self.ends.append(
                                {
                                    shell: self.passive.status(shell)
                                    for shell in self.passive.shells
                                }
                            )
                    self.ready.set()
                    pending = []
            assert self.closing.is_set()
        except Exception as exc:
            if not self.closing.is_set():
                self.failures.append(type(exc).__name__)

    def __call__(self, folder, base, args, observe=None):
        assert observe and (
            (args and args[0] == "run")
            or (not args and hasattr(observe, "direct_prompt"))
        )
        cmd, opts = options(folder, base)
        api = proc = conn = reader = resp = channel = None
        try:
            api = subprocess.Popen(
                cmd + ["serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
                stdin=subprocess.PIPE,
                **opts,
            )
            with selectors.DefaultSelector() as sel:
                sel.register(api.stdout, selectors.EVENT_READ)
                assert sel.select(10)
                head = api.stdout.readline(4096)
            assert head.endswith(b"\n") and api.poll() is None
            addr = json.loads(head)["url"].rstrip("/")
            assert re.fullmatch(r"http://127\.0\.0\.1:[1-9][0-9]{0,4}", addr)
            port = int(addr.split(":")[-1])
            assert 0 < port <= 65535
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            auth = base64.b64encode(
                ("opencode:" + opts["env"]["OPENCODE_PASSWORD"]).encode()
            ).decode()
            conn.request(
                "GET",
                "/api/event",
                headers={
                    "Authorization": "Basic " + auth,
                    "Accept": "text/event-stream",
                },
            )
            channel = conn.sock
            resp = conn.getresponse()
            assert resp.status == 200 and resp.getheader("Content-Type", "").startswith(
                "text/event-stream"
            )
            reader = threading.Thread(target=self.read, args=(resp,), daemon=True)
            reader.start()
            assert self.ready.wait(6) and not self.failures
            if hasattr(observe, "direct_prompt"):
                return observe.direct_prompt(self, folder, port, auth)
            proc = subprocess.Popen(
                cmd + args + ["--server", addr], stdin=subprocess.DEVNULL, **opts
            )
            lines = []

            def capture():
                try:
                    observe.watch(proc.stdout, base, lines)
                except Exception as exc:
                    self.failures.append(type(exc).__name__)
                    proc.stdout.read()

            readers = [
                threading.Thread(target=capture),
                threading.Thread(target=proc.stderr.read),
            ]
            for t in readers:
                t.start()
            proc.wait(timeout=25)
            for t in readers:
                t.join(2)
                assert not t.is_alive()
            self.end = time.monotonic_ns()
            assert proc.returncode == 0 and api.poll() is None and not self.failures
            self.session = observe.cli[0]["sessionID"]
            self.observe = observe
            if hasattr(observe, "after_process"):
                observe.after_process(self)
            time.sleep(0.15)
            assert not self.failures and api.poll() is None
            return b"".join(lines)
        finally:
            cleanup(proc)
            self.closing.set()
            if channel:
                try:
                    channel.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            if reader:
                reader.join(2)
            if resp:
                resp.close()
            if conn:
                conn.close()
            if api:
                try:
                    api.communicate(timeout=6)
                finally:
                    cleanup(api)
                assert api.returncode == 0 and (not reader or not reader.is_alive())

    def selected(self):
        return [
            (stamp, e["type"], e["data"])
            for stamp, e in self.records
            if (e.get("data") or {}).get("sessionID") == self.session
        ]


def measure(streamed, action, code, delay):
    tap = Tap()
    with patch.object(probe, "isolated", tap):
        x = trial(action, bool(code), delay, streamed)
    assert tap.passive and tap.passive.session == tap.session
    rows = tap.selected()

    def hits(kind):
        return [j for j, (_, k, d) in enumerate(rows) if k == "session." + kind]

    def time_at(i):
        return rows[i][0]

    def diff(i, j):
        return (time_at(i) - time_at(j)) // 1000

    def data(i):
        return rows[i][2]

    check = Order(tap.session)
    reference = [z for _, k, v in rows if (z := check.feed(k, v))]
    assert check.broken == tap.passive.broken and reference == tap.deliveries
    done = hits("execution.succeeded")
    stops = [i for i in hits("step.ended") if data(i)["finish"] == "stop"]
    starts = hits("execution.started")
    text = hits("text.delta")
    assert stops and text
    ok = len(done) == len(starts) == 1 and starts[0] < text[-1] < stops[-1] < done[0]
    enqueued = [
        i for i in hits("inbox.enqueued") if data(i)["item"]["type"] == "synthetic"
    ]
    delivered = [
        i
        for i in hits("inbox.delivered")
        if any(data(i)["inboxID"] == data(j)["inboxID"] for j in enqueued)
    ]
    incoming = hits("tool.called")
    edited = [i for i in incoming if "newString" in data(i)["input"]]
    assert len(edited) == int(action in ("memo", "edit", "late"))
    normal = len(enqueued) == len(delivered) == 1
    if normal:
        q = enqueued[0]
        f = delivered[0]
        meta = data(q)["item"]["payload"]["metadata"]
        assert (
            meta["exit"] == code
            and meta["source"] == "shell"
            and meta["state"] == "completed"
        )
        for rec in reference:
            assert (
                rec.code == code
                and rec.inbox == data(q)["inboxID"]
                and rec.shell == meta["shellID"]
            )
        job = next(
            j
            for j in hits("tool.success")
            if (data(j).get("metadata") or {}).get("shellID") == meta["shellID"]
        )
        end = hits("step.ended")[-2]
        x.update(
            lead_us=diff(f, q),
            before_end=q < end < f,
            prior_stop=q < stops[0] < f,
            before_edit=bool(edited and q < edited[0] < f),
            after_edit=bool(edited and edited[0] < q),
            bound_launch=job < q,
            before_send=time_at(q) < tap.observe.release_at,
        )
        if edited:
            x.update(edit_lead_us=diff(edited[0], q))
    assert not tap.failures
    x.update(
        wait_us=(tap.end - tap.observe.stamps[-1]) // 1000,
        success=len(done),
        starts=len(starts),
        idle=len(hits("idle")),
        failed=len(hits("execution.failed")) + len(hits("execution.interrupted")),
        execution_ok=ok,
        server_stops=len(stops),
        step_ok=len(stops) == 1 and stops[-1] > text[-1],
        relative_us=diff(done[0], stops[-1]) if done else None,
        items=len(enqueued),
        delivered=len(delivered),
        linked=len(reference),
        mark_edit=any(r.later_edit for r in reference),
        ambiguous=check.broken,
    )
    return x


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("expected no argument or smoke")
    for b, streamed, a, code, delay in managed():
        if sys.argv[1:] and (
            b
            or streamed != (a in ("edit", "late", "plain"))
            or (code == 0 and a != "plain")
        ):
            continue
        print(
            json.dumps(
                measure(streamed, a, code, delay) | dict(block=b),
                sort_keys=True,
                separators=(",", ":"),
            ),
            flush=True,
        )
