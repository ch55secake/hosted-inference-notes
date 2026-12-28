"""Explore post-patch contrasts. Never return an identifier, a filename or text."""

from __future__ import annotations

import posixpath as path
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "flow"), str(HERE.parent / "editions")]
from audit import additions, label
from audit import rows as parse
from ledger import MS, get_tools, pooled

MARKER = re.compile(r"^\s*(?:(?:[>+]\s*)?[0-9]{1,9}\s*(?:[|│:]|[>])|[|│])\s*")
MISSING = re.compile(r"no such file or directory|command not found|not found in", re.I)
ERROR = re.compile(r"\berror\b|\bfailed\b|\bfailure\b|--- fail:", re.I)
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def changes(event):
    part = get_tools(event["parts"])[0]
    wd = event.get("wd") or ""
    for f in (part["state"].get("metadata") or {}).get("files") or []:
        name = f.get("file")
        if not name:
            continue
        joined = path.normpath(path.join(wd, name))
        if not path.isabs(joined):
            continue
        patch = f.get("patch") or ""
        delta = parse(patch)
        if delta is None:
            continue
        added = {
            label(line[1:].strip()): line[1:].strip()
            for line in patch.splitlines()
            if line.startswith("+")
        }
        yield joined, delta, [(i, added[w]) for i, w in additions(delta) if w in added]


def inspect_change(event, root, old, current, later_edits):
    """Review only the last intervening patch, then test continuation evidence."""
    marks = set()
    body = ANSI.sub("", current)
    before = ANSI.sub("", old)
    lines = body.splitlines()
    if MISSING.search(body):
        marks.add("missing_phrase")
    for full, delta, added in changes(event):
        if not root or not full.startswith(path.normpath(root).rstrip("/") + "/"):
            continue
        marks.add("inside")
        relative = path.relpath(full, root)
        base = path.basename(full)
        if base in body:
            marks.add("basename")
        if relative in body:
            marks.add("relative")
        for n, payload in added:
            if payload in before or payload not in body:
                continue
            marks.add("substring")
            coords = re.compile(re.escape(base) + r"[:(]" + str(n) + r"(?!\d)")
            if coords.search(body):
                marks.add("coordinate")
            for i, line in enumerate(lines):
                if payload not in line:
                    continue
                near = [
                    s
                    for j, s in enumerate(
                        lines[max(0, i - 6) : i + 7], start=max(0, i - 6)
                    )
                    if j != i
                ]
                if not (
                    line.strip() == payload or MARKER.sub("", line).strip() == payload
                ):
                    marks.add("partial")
                    if any(ERROR.search(x) for x in [line, *near]):
                        marks.add("partial_error")
                    if ERROR.search(line):
                        marks.add("same_line_error")
                    if MISSING.search(line):
                        marks.add("same_line_missing")
                    if any(MISSING.search(x) for x in near):
                        marks.add("missing_near_substring")
                    if any(base in x for x in near):
                        marks.add("file_near_substring")
                    if any(relative in x for x in near):
                        marks.add("relative_near_substring")
                    if base in line:
                        marks.add("file_on_substring")
                    left, _, right = line.partition(payload)
                    if not right.strip():
                        marks.add("at_end")
                    if not left.strip():
                        marks.add("at_beginning")
                    if re.fullmatch(r"[\s\d|│>:+.\-]*", left + right):
                        marks.add("only_markers")
                    continue
                marks.add("row")
                if any(base in x for x in near):
                    marks.add("near_file")
                if any(relative in x for x in near):
                    marks.add("near_relative")
                if any(coords.search(x) for x in near):
                    marks.add("near_coordinate")
                if any(ERROR.search(x) for x in near):
                    marks.add("near_error")
                if any(MISSING.search(x) for x in near):
                    marks.add("near_missing")
            for e in later_edits:
                for other, update, _ in changes(e):
                    if full != other:
                        continue
                    marks.add("edited_again")
                    if any(
                        op == "-" and word == label(payload)
                        for op, _, _, word in update
                    ):
                        marks.add("removed")
                        if all(
                            op != "+" or word != label(payload)
                            for op, _, _, word in update
                        ):
                            marks.add("removed_no_readd")
    return marks


def contrasts(run, rows, triples):
    counts = defaultdict(Counter)
    patches = [i for i, z in enumerate(run.rows) if z.edit]
    for j, (job, b, mark) in enumerate(triples):
        t = job.task
        if not t.notice or t.exit:
            continue
        crossing = [i for i in patches if t.launch < i < t.after]
        if not crossing:
            continue
        latest = crossing[-1]
        end = next((i for i in patches if i >= t.after), len(run.rows))
        for tag in ("next", "reverse", "eventual", "command"):

            def eligible(idx, r):
                if (
                    r.command != t.command if tag == "command" else r.exact != t.exact
                ) or r.launch <= t.launch:
                    return False
                if tag == "eventual":
                    return True
                if tag == "reverse":
                    return idx < j and any(t.launch < i < r.launch for i in crossing)
                return latest < r.launch < end and r.after <= end

            peers = [
                idx for idx, (y, _, _) in enumerate(triples) if eligible(idx, y.task)
            ]
            c = counts[tag]
            c.update(base=1)
            if not peers:
                continue
            i = min(peers, key=lambda x: triples[x][0].task.launch)
            later, u, bit = triples[i]
            q = later.task
            c.update(
                n=1,
                fail=bool(q.exit),
                multiple=len(peers) > 1,
                agree=len({bool(triples[x][0].task.exit) for x in peers}) == 1,
                linked=bool(mark["confirmed"] and bit["confirmed"]),
                after=q.launch >= t.after,
                reverse=i < j,
            )
            if not q.exit or not (b and u):
                continue
            d = counts[tag + "_discord"]
            d.update(
                n=1,
                confirmed=bool(mark["confirmed"] and bit["confirmed"]),
                after=q.launch >= t.after,
                newer_build=u["id"] > b["id"],
                before=i < j,
                transferred=u.get("upload_files", 0) > 0,
                later_start=u["started_ns"] > b["started_ns"] + b["total_ns"],
                execution=u.get("execution_ns", 0) > 0,
            )
            for k in ["root", "workspace", "builder", "revision"]:
                d.update({"same_" + k: bool(b.get(k) and u.get(k) and b[k] == u[k])})
            onset = get_tools(rows[latest]["parts"])[0]["time"]["ran"]
            d.update(
                before_patch=b["started_ns"] + b["total_ns"] + 1000 * MS < onset * MS
            )
            successes = [
                (s, r, h)
                for s, r, h in triples
                if s.task.exact == q.exact
                and s.task.launch >= q.after
                and not s.task.exit
            ]
            edits = []
            if successes:
                a, _, a_mark = min(successes, key=lambda v: v[0].task.launch)
                edits = [rows[p] for p in patches if q.after <= p < a.task.launch]
                d.update(
                    further=1,
                    further_confirmed=a_mark["confirmed"],
                    further_edited=bool(edits),
                    further_clean=not any(
                        a.task.launch < p < a.task.after for p in patches
                    ),
                )
            d.update(
                inspect_change(rows[latest], b.get("root"), job.body, later.body, edits)
            )
    return {
        k: Counter({item: int(n) for item, n in c.items()}) for k, c in counts.items()
    }


def reduce(groups, nearby):
    return pooled(groups, nearby, contrasts)
