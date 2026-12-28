"""Read synthetic text placeholders and prepare a tiny versioned local diff."""

from __future__ import annotations

import difflib
import json
import sqlite3
import sys
import threading
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from previous import activate

PRIOR = activate()

import client
from review import Review


def version(b):
    return sha256(b).digest()


def diff(b):
    return "".join(
        difflib.unified_diff(
            client.START["ticket.txt"].splitlines(True),
            b.decode().splitlines(True),
            "old",
            "new",
        )
    )


def snapshot(profile):
    assert profile.parent.parent == Path(
        "/private/tmp"
    ) and profile.parent.name.startswith("hin-wire-")
    files = list(profile.rglob("opencode.db"))
    if not files:
        return []
    (db,) = files
    assert db.resolve() == db and db.is_relative_to(profile)
    c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=0.01)
    try:
        c.execute("PRAGMA query_only=ON")
        c.execute("PRAGMA trusted_schema=OFF")
        return c.execute("""SELECT p.ordinal,p.type,length(json_extract(p.data,'$.text')),json_extract(p.data,'$.native.phase')
             FROM session_message m JOIN session_part p ON p.session_id=m.session_id AND p.message_id=m.id
             WHERE m.type='assistant' AND m.seq=(SELECT seq FROM session_message WHERE type='assistant' ORDER BY seq LIMIT 1 OFFSET 1)
             AND p.type IN ('text','tool') ORDER BY p.ordinal""").fetchall()
    except sqlite3.OperationalError as e:
        if not any(s in str(e) for s in ("no such table", "locked", "busy")):
            raise
        return []
    finally:
        c.close()


Parent = client.Trial


class Watch(Parent):
    def prepare(self, cfg, work, profile):
        super().prepare(cfg, work, profile)
        self.dest = work / "ticket.txt"
        self.cue = Review()
        self.mark = None
        self.first_phase = None
        self.placed = None
        self.route = "none"
        self.fail = []
        self.tries = 0
        self.done = threading.Event()
        self.loop = None
        if self.on:
            self.loop = threading.Thread(target=self.run, daemon=True)
            self.loop.start()

    def run(self):
        ref = version(client.END["ticket.txt"].encode())
        known = False
        try:
            while not self.done.wait(0.010):
                # Observe after the test server has started the second response.
                if not self.sent:
                    continue
                rows = snapshot(self.profile)
                self.tries += 1
                if not rows:
                    continue
                buf = self.dest.read_bytes()
                ver = version(buf)
                if not known:
                    assert ver == ref
                    self.cue.patched(ver)
                    known = True
                current = None
                for slot, ty, n, phase in rows:
                    if ty == "tool":
                        current = None
                        break
                    current = (slot, ty, n, phase)
                if not current:
                    self.cue.before_tool()
                    continue
                slot, _, n, phase = current
                stamp = client.now()
                if phase == client.F and self.first_phase is None:
                    self.first_phase = stamp
                cue = self.cue.poll(ver, stamp / 1000, slot, empty=n == 0, phase=phase)
                if cue is None:
                    continue
                if cue.kind == "discard":
                    self.placed = None
                    continue
                assert cue.kind == "prepare" and self.mark is None
                self.placed = (cue.epoch, diff(buf))
                self.mark = client.now()
                self.route = "pending" if n == 0 else "label"
        except Exception as exc:
            self.fail.append(exc)

    def finish(self, profile):
        self.done.set()
        if self.loop:
            self.loop.join(2)
            assert not self.loop.is_alive()
        if self.fail:
            raise self.fail[0]
        super().finish(profile)
        actual = self.dest.read_bytes()
        assert actual == client.END["ticket.txt"].encode()
        final = self.stops[1][1] == "stop"
        close = self.cue.finish(version(actual), clean=final, reported=final)
        self.usable = False
        if self.placed:
            assert (
                close
                and close.epoch == self.placed[0]
                and self.placed[1] == diff(actual)
            )
            self.usable = close.kind == "ready"
            assert final == self.usable
        if not final:
            assert not self.usable


def single(k, slow, on):
    observed = []

    def build(*args):
        trial = Watch(*args)
        observed.append(trial)
        return trial

    client.Trial = build
    try:
        details, requests = client.trial(k, on, slow)
    finally:
        client.Trial = Parent
    (watcher,) = observed

    def lead(ts):
        return watcher.stops[1][0] - ts if ts is not None else None

    return dict(
        case=k,
        paced=slow,
        enabled=on,
        calls=len(requests),
        route=watcher.route,
        polls=watcher.tries,
        lead_us=lead(watcher.mark),
        phase_us=lead(watcher.first_phase),
        usable=watcher.usable,
        stop=details["stop"],
        equal_diff=True,
    ), requests


def plan():
    return [
        ("early", True),
        ("late", True),
        ("promotion", True),
        ("absent", True),
        ("false_end", True),
        ("early", False),
    ]


def pairs(smoke):
    for block in range(3):
        for j, (case, slow) in enumerate(plan()):
            if smoke and (block or j not in (0, 4)):
                continue
            first = (block + j) % 2 == 0
            a, ra = single(case, slow, first)
            b, rb = single(case, slow, not first)
            assert ra == rb and a["calls"] == b["calls"] and a["stop"] == b["stop"]
            for i, x in enumerate([a, b]):
                yield x | dict(block=block, position=i, matched=True)


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("use no argument or smoke")
    for x in pairs(bool(sys.argv[1:])):
        print(json.dumps(x, separators=(",", ":"), sort_keys=True), flush=True)
