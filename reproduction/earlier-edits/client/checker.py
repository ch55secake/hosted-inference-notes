"""The checker sees a disposable closed unit from the fixed synthetic workload."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic_ns

from fixture import (
    CONFIG,
    ORIGINAL,
    READ,
    SAFE,
    accepts,
    digest,
    encode,
    identity,
    preview,
    validator,
)

COMPILER = "2fcf9d85ba6bc78eac71afc2d008efceace6fef15d4b812c5cf625bf825935d1"
RULE = Path(__file__).with_name("types.sb")


def stamp():
    return monotonic_ns() // 1000


def binary(target):
    path = Path(target).resolve(strict=True)
    if (
        sys.platform != "darwin"
        or not __debug__
        or not path.is_file()
        or digest(path.read_bytes()) != COMPILER
    ):
        raise ValueError("requires the pinned macOS compiler")
    libs = {f.name: digest(f.read_bytes()) for f in path.parent.glob("lib*.d.ts")}
    if (
        digest(encode(libs))
        != "a2f0aac9730437df99ccceb6c259ee35667988fe2b51f4046bd17eb59f159913"
    ):
        raise ValueError("compiler library mismatch")
    return path


def files(work, keys=READ):
    src = {}
    for key in keys:
        path = work / key
        st = path.lstat()
        if (
            path.resolve() != path
            or not path.is_file()
            or st.st_nlink != 1
            or st.st_size > 512
        ):
            raise ValueError("fixture")
        data = path.read_bytes().decode()
        if data not in SAFE[key]:
            raise ValueError("unexpected input")
        src[key] = data
    return src


def compile_one(target, source):
    begin = stamp()
    state = validator(source)
    with tempfile.TemporaryDirectory(
        prefix="hin-unit-", dir="/private/tmp"
    ) as directory:
        copy = Path(directory)
        assert copy == copy.resolve()
        for key, x in state.items():
            (copy / key).write_bytes(x.encode())
        args = [
            "/usr/bin/sandbox-exec",
            "-DUSERHOME=" + str(Path.home()),
            "-DCOPY=" + directory,
            "-f",
            str(RULE.resolve()),
            str(target),
            "--pretty",
            "false",
            "--project",
            CONFIG,
        ]
        env = dict(
            HOME=directory,
            PATH="/usr/bin:/bin",
            TMPDIR=directory,
            LC_ALL="C",
            GOMAXPROCS="2",
            NO_COLOR="1",
            GOTELEMETRY="off",
        )
        p = subprocess.run(
            args,
            cwd=directory,
            env=env,
            capture_output=True,
            timeout=5,
            stdin=subprocess.DEVNULL,
        )
        out = p.stdout + p.stderr
        assert files(copy) == state
        if p.returncode == 0 and not out:
            ok = True
        elif (
            p.returncode in (1, 2)
            and b"error TS2322:" in out
            and out.count(b"error TS") == 1
        ):
            ok = False
        else:
            raise ValueError(
                "fixture type checker result: "
                + str(p.returncode)
                + " "
                + out.decode(errors="replace")[:260]
            )
        assert ok == accepts(state)
    return dict(
        begin=begin, end=stamp(), ok=ok, version=identity(state), diagnostic=digest(out)
    )


class Policy:
    """One approved service, one result per exact tuple of declared inputs."""

    def __init__(self, mode, target, fn=compile_one, start=ORIGINAL):
        self.start = dict(start)
        assert mode in ("early", "final", "post")
        self.mode = mode
        self.target = target
        self.fn = fn
        self.buf = ""
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.events = []
        self.jobs = {}
        self.accepted = None
        self.reply = None
        self.stale = 0
        self.at_hook = None
        self.sent = None

    def launch(self, image, reason):
        state = validator(image)
        key = tuple(state[x] for x in READ)
        if key not in self.jobs:
            if len(self.jobs) >= 3:
                raise ValueError("job cap")
            self.events.append(
                dict(when=stamp(), reason=reason, version=identity(state))
            )
            self.jobs[key] = self.pool.submit(self.fn, self.target, state)
        return self.jobs[key]

    def feed(self, part):
        if self.reply is not None:
            raise ValueError("late data")
        old = len(self.buf)
        self.buf += part
        if len(self.buf) > 4096:
            raise ValueError("argument cap")
        if self.mode == "early" and not self.jobs:
            token = "*** Update File: "
            pos = self.buf.find(token, max(0, old - len(token) + 1))
            while pos >= 0:
                end = pos + len(token)
                chunk = preview(self.buf[:end], self.start)
                if chunk is not None:
                    self.launch(chunk, "section")
                    break
                pos = self.buf.find(token, end)
        if self.mode != "post" and self.buf.endswith('"}'):
            image = preview(self.buf, self.start)
            if image is not None:
                self.launch(image, "arguments")

    def on_apply(self, load):
        self.at_hook = stamp()
        if self.reply is not None:
            raise ValueError("duplicate receipt")
        for _ in range(2):
            image = validator(load())
            result = self.launch(image, "accepted").result(timeout=6)
            if validator(load()) != image:
                self.stale += 1
                continue
            assert identity(image) == result["version"]
            self.accepted = result
            state = "passed" if result["ok"] else "failed (TS2322)"
            self.reply = (
                "Type check " + state + " for accepted inputs " + result["version"]
            )
            self.sent = stamp()
            return self.reply
        raise ValueError("changed during verification")

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=False)
        return [q.result() for q in self.jobs.values()]
