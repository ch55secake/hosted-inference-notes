"""Show a bounded view of one approved finite command. Preserve the producer exit.

This helper has no permission system. Run only commands you have already
approved. It does not implement shell syntax, interaction, or background jobs.
The outer runner must impose its ordinary time and resource limits.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Receipt:
    status: int
    shown: bytes
    size: int
    byte_cut: bool


class View:
    """Keep at most cap bytes. Only LF delimits lines, as in head and tail."""

    def __init__(self, side, lines, cap):
        if (
            side not in ("head", "tail")
            or type(lines) is not int
            or not 1 <= lines <= 100000
            or type(cap) is not int
            or not 1 <= cap <= 1048576
        ):
            raise ValueError("invalid view")
        self.side, self.lines, self.cap = side, lines, cap
        self.buf = bytearray()
        self.size = 0
        self.adjacent = None

    def feed(self, block):
        if not block:
            return
        self.size += len(block)
        if self.side == "head":
            self.buf.extend(block[: self.cap - len(self.buf)])
        else:
            if len(block) > self.cap:
                self.adjacent = block[-self.cap - 1]
                self.buf = bytearray(block[-self.cap :])
            else:
                self.buf.extend(block)
                if len(self.buf) > self.cap:
                    self.adjacent = self.buf[-self.cap - 1]
                    del self.buf[: -self.cap]

    def finish(self, status):
        b = bytes(self.buf)
        clipped = self.size > self.cap
        if self.side == "head":
            end = 0
            for _ in range(self.lines):
                p = b.find(b"\n", end)
                if p < 0:
                    break
                end = p + 1
            else:
                b = b[:end]
                clipped = False
        else:
            end = len(b) - int(b.endswith(b"\n"))
            for _ in range(self.lines):
                p = b.rfind(b"\n", 0, end)
                if p < 0:
                    if self.adjacent == 10 and _ + 1 == self.lines:
                        clipped = False
                    break
                end = p
            else:
                b = b[end + 1 :]
                clipped = False
        return Receipt(status, b, self.size, clipped)


def run(argv, side, lines, cap):
    if not argv or not argv[0]:
        raise ValueError("supply a program")
    view = View(side, lines, cap)
    with subprocess.Popen(
        list(argv),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        shell=False,
    ) as proc:
        for b in iter(lambda: proc.stdout.read(65536), b""):
            view.feed(b)
        return view.finish(proc.wait())


def main(args=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("side", choices=("head", "tail"))
    p.add_argument("lines", type=int, choices=None)
    p.add_argument("--bytes", dest="cap", type=int, default=16384)
    p.add_argument("--json", action="store_true")
    raw = sys.argv[1:] if args is None else args
    if "--" not in raw:
        p.error("use -- before the program")
    i = raw.index("--")
    a = p.parse_args(raw[:i])
    try:
        q = run(raw[i + 1 :], a.side, a.lines, a.cap)
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    if a.json:
        print(
            json.dumps(
                dict(
                    returncode=q.status,
                    total_bytes=q.size,
                    byte_cut=q.byte_cut,
                    view=q.shown.decode("utf8", "replace"),
                ),
                ensure_ascii=True,
                separators=(",", ":"),
            )
        )
    else:
        sys.stdout.buffer.write(q.shown)
        sys.stdout.buffer.flush()
        if q.byte_cut:
            print("\n[view restricted by byte limit]", file=sys.stderr)
    return q.status if q.status >= 0 else 128 - q.status


if __name__ == "__main__":
    raise SystemExit(main())
