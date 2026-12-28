"""Separate recorder errors and out-of-frame updates from apparent inactivity."""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from progress import mark, mass, prepared
from reader import get_tools, label, name, project, readclock, stream, text, valid

HUNK = re.compile(
    r"^@@ -(\d{1,9})(?:,(\d{1,9}))? \+(\d{1,9})(?:,(\d{1,9}))? @@(?: .*)?$"
)


def rows(patch):
    if type(patch) is not str or len(patch) > 2000000:
        return None
    out = []
    seen = False
    old = new = 0
    for line in patch.split("\n"):
        if line.startswith("\\ "):
            continue
        if not old and not new:
            h = HUNK.fullmatch(line)
            if not h:
                if seen and line.strip():
                    return None
                continue
            a, old, b, new = [int(k) if k is not None else 1 for k in h.groups()]
            seen = True
            continue
        if not line or line[0] not in "+- ":
            return None
        tag = line[0]
        payload = line[1:].strip()
        if len(payload) >= 12:
            out.append((tag, a, b, label(payload)))
        if tag != "+":
            a += 1
            old -= 1
        if tag != "-":
            b += 1
            new -= 1
        if min(old, new) < 0:
            return None
    return out if seen and not old and not new else None


def location(key, root):
    if not isinstance(key, str) or not key:
        return None
    if not posixpath.isabs(key):
        return "relative"
    directory = posixpath.normpath(root)
    path = posixpath.normpath(key)
    return "inside" if path.startswith(directory.rstrip("/") + "/") else "outside"


def additions(delta):
    old = {word for op, _, _, word in delta if op == "-"}
    return {(pos, word) for op, _, pos, word in delta if op == "+" and word not in old}


def data(v, base):
    r = project(v)
    p = get_tools(v["parts"])
    m = v["message"]
    tag = (
        "empty"
        if not r.tools and not r.report and r.silent
        else "bad"
        if r.failed == ("patch",) and r.tools == 1
        else "flat"
        if r.edit and r.start and r.start == r.end
        else ""
    )
    er = m.get("error") or {}
    kind = er.get("type") if isinstance(er, dict) else None
    status = (
        "transport"
        if kind == "provider.transport"
        else "aborted"
        if kind == "aborted"
        else "error"
        if er
        else "retry"
        if m.get("retry")
        else "normal"
    )
    timing = readclock(m)
    z = Counter(r.amounts())
    z.update({status: 1, status + "_ms": z["ms"]})
    if timing:
        t, f, s, e = timing
        z.update(first=f - t, stream=s - f, post=e - s)
    if tag == "bad":
        line = str((p[0].get("state") or {}).get("error") or "").lower()
        for pattern, k in (
            ("timed out", "timeout"),
            ("find expected", "placement"),
            ("interrupt", "interrupt"),
        ):
            if pattern in line:
                z.update({k: 1, k + "_ms": z["ms"]})
    changes = []
    observations = []
    for tool in p:
        if not valid(tool):
            continue
        state = tool.get("state") or {}
        if name(tool) == "read":
            path = (state.get("input") or {}).get("path")
            body = text(tool).splitlines()
            if (
                not path
                or not body
                or not body[0].startswith("Read file " + path + ", lines ")
            ):
                continue
            a = set()
            for item in body[1:]:
                match = re.fullmatch(r"([1-9]\d{0,8}): (.*)", item)
                if match and len(match[2].strip()) >= 12:
                    a.add((int(match[1]), label(match[2].strip())))
            observations.append((label(path), a))
        if name(tool) != "patch":
            continue
        files = (state.get("metadata") or {}).get("files") or []
        locs = []
        for f in files:
            key = f.get("file")
            loc = location(key, base)
            d = f.get("patch") or ""
            delta = rows(d)
            if tag == "flat":
                z.update(
                    files=1,
                    hunks="@@ " in d,
                    parsed=delta is not None,
                    valid_add=bool(additions(delta or [])),
                    inserted=f.get("status") == "added",
                    removed=f.get("status") == "deleted",
                    modified=f.get("status") == "modified",
                )
                z["files_" + (loc or "unknown")] += 1
            locs.append(loc)
            if loc:
                changes.append((label(key), delta or []))
        if tag == "flat":
            z.update(
                outside="outside" in locs,
                all_out=bool(locs) and set(locs) == {"outside"},
                all_in=bool(locs) and set(locs) == {"inside"},
            )
    return tag, status, z, changes, observations


def analyze(base, source):
    c = defaultdict(Counter)
    costs = defaultdict(list)
    for run, group in chunks(source):
        info = [data(v, base) for v in group]
        keep = {}
        seen = set()
        for i, (tag, st, z, changes, receipts) in enumerate(info):
            if tag:
                nxt = i + 1 < len(info)
                costs[tag].append(z["ms"])
                c[tag].update(z)
                c[tag].update(
                    adjacent=nxt, next_normal=nxt and info[i + 1][1] == "normal"
                )

            def match(key, a, kind):
                if key in keep:
                    j, items = keep[key]
                    if j < i and (items & a):
                        seen.add(j)
                        c["flat"][kind] += 1

            for key, a in receipts:
                match(key, a, "later_read_files")
            for key, delta in changes:
                old = {(pos, w) for op, pos, _, w in delta if op != "+"}
                match(key, old, "later_patch_files")
                keep.pop(key, None)
                if tag == "flat":
                    keep[key] = (i, additions(delta))
        c["flat"]["later_decisions"] += len(seen)
    return c, costs


def chunks(source):
    """Keep only notices between adjacent assistant decisions."""
    buf = []
    for v in source:
        if v["kind"] == "assistant":
            buf.append(v)
            if v["message"].get("finish") != "stop" or not project(v).report:
                continue
        elif v["kind"] == "notice":
            continue
        if buf:
            yield None, buf
        buf = []
    if buf:
        yield None, buf


def cleaner(events):
    out = defaultdict(Counter)
    for run, receipts in prepared(events, True):
        sets, _ = mark(run, receipts)
        without = sets["inclusive"] - sets["empty"] - sets["flat"] - sets["all_error"]
        alt = sets["reversed_patches"] | sets["stable"] | sets["bad_patch"]
        for rule, group in (
            ("minus", without),
            ("normal_only", {j for j in without if run.rows[j].ok}),
            ("traces", alt),
            ("without_flat", sets["inclusive"] - sets["flat"]),
        ):
            out[rule].update(mass(run.rows, group))
    return out


def combine(samples):
    out = defaultdict(Counter)
    costs = defaultdict(list)
    for a, b in samples:
        for k, v in a.items():
            out[k].update(v)
        for k, v in b.items():
            costs[k].extend(v)
    for k, t in costs.items():
        out[k].update(max_ms=max(t), five_ms=sum(sorted(t)[-5:]))
    return dict(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("paths", nargs="+")
    args = p.parse_args()

    def ingest():
        for arg in args.paths:
            base, file = arg.split("=", 1)
            a, b = analyze(base, stream(file))
            a.update(cleaner(stream(file)))
            yield a, b

    try:
        out = combine(ingest())
    except Exception:
        raise SystemExit("Invalid input.") from None
    print(json.dumps(out, sort_keys=True, indent=1))
