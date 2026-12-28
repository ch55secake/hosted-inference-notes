"""Match projected build histories to check results. Command text is inert."""

from __future__ import annotations

import posixpath
import re
import shlex
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "editions"), str(HERE.parent / "flow")]
from exposure import batches
from reader import build, get_tools, label, shell, text

MS = 1_000_000
ID = re.compile(r"\bnova\s+history\s+(?:logs|show)\s+([0-9]{1,18})\b")


def direct(command):
    """Accept a direct invocation within the standalone grammar of paper 90."""
    args = shlex.split(command)
    if args[:1] != ["nova"]:
        return None
    args = args[1:]
    while args and args[0] in ("--compact", "--quiet", "--verbose"):
        args = args[1:]
    if args[:2] == ["run", "--"]:
        args = args[2:]
    return args or None


def valid(t):
    return type(t) is int and t > 0


@dataclass(frozen=True, slots=True)
class Job:
    task: object
    tool: dict
    ready: int
    body: str

    def argv(self):
        return direct(self.tool["state"]["input"]["command"])

    @property
    def at(self):
        return (self.tool.get("time") or {}).get("ran")

    def directory(self, events):
        g = self.tool["state"]["input"].get("workdir")
        current = events[self.task.launch].get("wd")
        if g and posixpath.isabs(g):
            return posixpath.normpath(g)
        if not current or not posixpath.isabs(current):
            return None
        return posixpath.normpath(posixpath.join(current, g or ""))


def collect(batch):
    """Preserve the order of completed foreground results and linked notices."""
    run = build(batch, True)
    queue = {}
    rows = []
    out = []
    for item in batch:
        if item["kind"] == "notice":
            m = item["metadata"]
            earlier = queue.pop(m.get("shellID"), None)
            if earlier and m.get("state") == "completed" and type(m.get("exit")) is int:
                out.append(
                    (*earlier, item.get("created"), item.get("body") or "", m["exit"])
                )
            continue
        i = len(rows)
        rows.append(item)
        for t in get_tools(item["parts"]):
            z = shell(t, i)
            if not z or not z[1].standard:
                continue
            sid, q = z
            if sid:
                queue[sid] = (i, t)
            elif sid is None:
                out.append(
                    (i, t, (t.get("time") or {}).get("completed"), text(t), q.exit)
                )
    tasks = [r for r in run.returns if r.standard]
    jobs = []
    for (i, t, f, body, code), r in zip(out, tasks, strict=True):
        assert (r.launch, r.exact, r.exit) == (i, label(t["state"]["input"]), code)
        jobs.append(Job(r, t, f, body))
    return run, rows, jobs


def match(j, nearby):
    args = j.argv()
    metrics = Counter(direct=bool(args), timed=valid(j.at) and valid(j.ready))
    if not args or not metrics["timed"]:
        return None, metrics
    all_rows = [
        row for row in nearby(j.at) if row["argv"] == args and valid(row["started_ns"])
    ]
    chosen = None
    for tag, shift, limit in (
        ("primary", 0, 500),
        ("quick", 0, 100),
        ("middle", 0, 200),
        ("broad", 0, 2000),
        ("minus", -30000, 500),
        ("plus", 30000, 500),
    ):
        items = [
            r
            for r in all_rows
            if (j.at + shift - 1) * MS <= r["started_ns"] <= (j.at + shift + limit) * MS
        ]
        metrics[tag] = int(len(items) == 1)
        if tag == "primary":
            metrics["ambiguous"] = int(len(items) > 1)
            if len(items) == 1:
                chosen = items[0]
    return chosen, metrics


def confirm(j, events, row, used):
    """A record number in the notice is a cross-check, never a source of authority."""
    refs = list(map(int, ID.findall(j.body)))
    root = row["root"]
    current = j.directory(events)
    linked = bool(current and root and current == posixpath.normpath(root))
    duration = row["total_ns"] if valid(row.get("total_ns")) else 0
    finish = row["started_ns"] + duration
    phase = sum(
        (row.get(k) or 0)
        for k in ("queue_ns", "sync_ns", "execution_ns", "retrieval_ns")
    )
    ordered = valid(duration) and finish <= (j.ready + 1) * MS
    code = type(row["exit_code"]) is int and row["exit_code"] == j.task.exit
    same = bool(refs) and all(v == row["id"] for v in refs)
    pid = (j.tool["state"].get("metadata") or {}).get("pid")
    keep = used == 1 and linked and code and ordered and (same or not refs)
    return Counter(
        unique=used == 1,
        directory=linked,
        reference=bool(refs),
        identical=same,
        conflict=bool(refs) and not same,
        feasible=ordered,
        status=code,
        missing=type(row["exit_code"]) is not int,
        disagreement=type(row["exit_code"]) is int and not code,
        positive_duration=valid(duration),
        polarity=type(row["exit_code"]) is int
        and bool(row["exit_code"]) == bool(j.task.exit),
        pid=valid(pid) and pid == row.get("pid"),
        phase_check=valid(duration) and 0 < phase <= duration + MS,
        linked=keep,
        confirmed=keep and same,
    )


def sequences(groups, nearby, partition=batches):
    """Keep only the projected, already matched records until reuse checks finish."""
    buffers = []
    uses = Counter()
    for group, sequence in groups:
        for batch in partition(sequence):
            run, rows, jobs = collect(batch)
            if not jobs:
                continue
            results = []
            for job in jobs:
                row, m = match(job, nearby)
                if row is not None:
                    if not valid(row["id"]):
                        raise ValueError("build id")
                    uses[row["id"]] += 1
                results.append((job, row, m))
            buffers.append((group, run, rows, results))
    for group, run, rows, results in buffers:
        for j, b, marks in results:
            if b is not None:
                marks.update(confirm(j, rows, b, uses[b["id"]]))
        yield group, run, rows, results


def pooled(groups, nearby, reduce, partition=batches):
    counts = defaultdict(Counter)
    sets = defaultdict(set)
    projects = defaultdict(set)
    for (session, project), run, rows, pairs in sequences(groups, nearby, partition):
        for k, v in reduce(run, rows, pairs).items():
            if not v:
                continue
            counts[k].update(v)
            sets[k].add(session)
            projects[k].add(project)
    for k in sets:
        counts[k].update(sessions=len(sets[k]), projects=len(projects[k]))
    return dict(counts)
