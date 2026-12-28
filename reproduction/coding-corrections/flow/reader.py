"""Read ordered OpenCode events. Local data in memory only. Never execute a command."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "public")]
from previous import activate

PRIOR = activate()

from observe import get_tools, has_text, identify, name, readclock, tokens, valid
from signals import check, flags


def label(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).digest()


def text(p):
    return "\n".join(
        x["text"]
        for x in (p.get("state") or {}).get("content") or []
        if x.get("type") == "text" and type(x.get("text")) is str
    )


def identity(p):
    return label((p.get("state") or {}).get("input"))


def patch_paths(p):
    return frozenset(
        label(x["file"])
        for x in ((p.get("state") or {}).get("metadata") or {}).get("files") or []
        if type(x.get("file")) is str and x["file"]
    )


@dataclass(frozen=True, slots=True)
class Result:
    launch: int
    after: int
    exact: bytes
    command: bytes
    standard: bool
    broad: bool
    exit: int
    notice: bool = False
    red: bool = False


@dataclass(frozen=True, slots=True)
class Step:
    edit: bool = False
    paths: frozenset = frozenset()
    start: object = None
    end: object = None
    ok: bool = True
    report: bool = False
    ms: int | None = 0
    generated: int = 0
    fresh: int = 0
    tools: int = 0
    failed: tuple = ()
    silent: bool = True

    def changed(self):
        return bool(self.start and self.end and self.start != self.end)

    def amounts(self):
        return dict(
            n=1,
            ms=self.ms or 0,
            timed=int(self.ms is not None),
            capped=min(60000, self.ms or 0),
            generated=self.generated,
            fresh=self.fresh,
            tools=self.tools,
            edits=int(self.edit),
        )


@dataclass(frozen=True, slots=True)
class Run:
    rows: tuple
    returns: tuple
    audit: Counter


def project(event):
    m = event["message"]
    ps = event["parts"]
    ts = get_tools(ps)
    snap = (m.get("snapshot") or {}) if event["linked"] is True else {}
    if type(event["linked"]) is not bool:
        raise ValueError("location")
    ok = not m.get("error") and not m.get("retry") and all(valid(t) for t in ts)
    stop = ok and not ts and m.get("finish") == "stop" and has_text(ps)
    edit = ok and len(ts) == 1 and name(ts[0]) == "patch"
    tick = readclock(m)
    z = tokens(m)
    return Step(
        edit,
        patch_paths(ts[0]) if edit else frozenset(),
        snap.get("start"),
        snap.get("end"),
        ok,
        stop,
        tick[-1] - tick[0] if tick else None,
        z["visible"] + z["reason"],
        z["fresh"],
        len(ts),
        tuple(name(t) for t in ts if (t.get("state") or {}).get("status") == "error"),
        not has_text(ps),
    )


def shell(p, i):
    if name(p) != "shell" or not valid(p):
        return None
    st = p.get("state") or {}
    inp = st.get("input") or {}
    meta = st.get("metadata") or {}
    cmd = inp.get("command")
    if type(cmd) is not str or not cmd:
        return None
    standard = identify(p) == "check"
    broad = standard or check(cmd)
    exitcode = meta.get("exit")
    rec = Result(
        i,
        i + 1,
        identity(p),
        label((cmd, inp.get("workdir"))),
        standard,
        broad,
        exitcode,
        False,
        broad and flags(text(p))[0],
    )
    if type(exitcode) is int and inp.get("background") in (False, None):
        return None, rec
    sid = meta.get("shellID")
    if type(sid) is str and sid and meta.get("status") == "running":
        return sid, rec
    return False, rec


def build(items, async_mode):
    rows = []
    pending = {}
    seen = set()
    out = []
    audit = Counter()
    for obj in items:
        if obj["kind"] == "notice":
            assert async_mode
            meta = obj["metadata"]
            audit["notices"] += 1
            sid = meta.get("shellID")
            q = pending.pop(sid, None)
            if (
                q is not None
                and meta.get("state") == "completed"
                and type(meta.get("exit")) is int
            ):
                audit.update(matched=1, matched_check=q.standard)
                out.append(
                    replace(
                        q, after=len(rows), notice=True, exit=meta["exit"], red=False
                    )
                )
            else:
                audit["unresolved_notice"] += 1
            continue
        j = len(rows)
        rows.append(project(obj))
        for p in get_tools(obj["parts"]):
            if name(p) != "shell":
                continue
            audit["shell"] += 1
            got = shell(p, j)
            if got is None:
                audit["unsuitable"] += 1
                continue
            sid, q = got
            audit.update(check_launch=q.standard, broad_launch=q.broad)
            if sid is None:
                out.append(q)
            elif sid is not False:
                audit.update(pending=1, pending_check=q.standard)
                if sid in seen:
                    raise ValueError("ambiguous shell identifier")
                seen.add(sid)
                pending[sid] = q
            else:
                audit["indeterminate"] += 1
    audit["runs"] = int(bool(rows))
    return Run(tuple(rows), tuple(out), audit)


def runs(source, async_mode=False):
    segment = []
    for event in source:
        if event["kind"] == "assistant":
            segment.append(event)
            m = event["message"]
            if m.get("finish") != "stop" or not project(event).report:
                continue
        elif async_mode and event["kind"] == "notice":
            if event["metadata"].get("source") != "shell":
                raise ValueError("notice")
            segment.append(event)
            continue
        if segment:
            yield build(segment, async_mode)
            segment = []
    if segment:
        yield build(segment, async_mode)


def stream(path):
    with Path(path).open("rb") as f:
        for row in f:
            yield json.loads(row)


def input_groups(args):
    for arg in args:
        g, name = arg.split("=", 1)
        if not g or not name:
            raise ValueError("arguments")
        yield g, stream(name)
