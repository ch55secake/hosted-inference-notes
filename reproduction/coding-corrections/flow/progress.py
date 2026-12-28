"""What do repeated state and output observations establish about a decision?"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cycles import mass, measure, pooled
from reader import build, get_tools, identity, input_groups, label, name, project, valid


@dataclass(frozen=True, slots=True)
class Display:
    name: str
    query: bytes
    result: bytes
    n: int
    first: bool


def receipt(p):
    typ = name(p)
    if typ not in ("read", "grep", "glob", "shell") or not valid(p):
        return None
    state = p.get("state") or {}
    meta = state.get("metadata") or {}
    if typ == "shell":
        if (state.get("input") or {}).get("background") not in (False, None):
            return None
        if type(meta.get("exit")) is not int or meta["exit"] != 0:
            return None
    chunks = state.get("content") or []
    if not chunks or not all(
        x.get("type") == "text" and type(x.get("text")) is str for x in chunks
    ):
        return None
    body = [x["text"] for x in chunks]
    return Display(
        typ,
        identity(p),
        label(body),
        sum(len(x.encode()) for x in body),
        any(x.strip() for x in body),
    )


def prepared(source, async_mode=False):
    segment = []
    receipts = []
    for obj in source:
        if obj["kind"] == "assistant":
            segment.append(obj)
            receipts.append(tuple(receipt(t) for t in get_tools(obj["parts"])))
            if obj["message"].get("finish") != "stop" or not project(obj).report:
                continue
        elif async_mode and obj["kind"] == "notice":
            if obj["metadata"].get("source") != "shell":
                raise ValueError("notice")
            segment.append(obj)
            continue
        if segment:
            yield build(segment, async_mode), receipts
            segment = []
            receipts = []
    if segment:
        yield build(segment, async_mode), receipts


def repeat(rows, displays):
    seen = set()
    answer = set()
    same = set()
    last = None
    targets = defaultdict(set)
    count = Counter()
    for i, (q, evidence) in enumerate(zip(rows, displays, strict=True)):
        if q.start != last or not q.start or not q.ok or q.start != q.end:
            same.clear()
        last = q.end
        take = [d for d in evidence if d is not None]
        raw = [(d.name, d.result) for d in take]
        exact = [(d.name, d.query, d.result) for d in take]
        count.update(
            visible=len(take),
            bytes=sum(d.n for d in take),
            exact=sum(k in seen for k in exact),
            result=sum(k in answer for k in raw),
        )
        if take and q.ok and len(take) == q.tools:
            targets["text"].add(i)
            nonblank = all(d.first for d in take)
            long = all(d.n >= 64 for d in take)
            native = all(d.name != "shell" for d in take)
            for rule, flag in (
                ("result", all(k in answer for k in raw)),
                ("exact", all(k in seen for k in exact)),
                ("stable", all(k in same for k in exact)),
            ):
                if flag:
                    targets[rule + "_any"].add(i)
                    if nonblank:
                        targets[rule].add(i)
                        if q.silent:
                            targets[rule + "_silent"].add(i)
                        if long:
                            targets[rule + "_64"].add(i)
                        if native:
                            targets[rule + "_native"].add(i)
                        if native and q.silent:
                            targets[rule + "_native_silent"].add(i)
        seen.update(exact)
        answer.update(raw)
        if q.ok and q.start and q.start == q.end:
            same.update(exact)
    assert targets["stable"] <= targets["exact"] <= targets["result"] <= targets["text"]
    return targets, count


def reversals(rows, clean=False):
    """Return the union of all closed change intervals, optionally with a patch.

    Anchor each version at the first decision leaving it. The latest return
    includes every earlier closed excursion at that version. Use a difference
    array to avoid charging prefixes twice.
    """
    diff = [[0] * (len(rows) + 1) for _ in range(2)]
    anchor = {}
    last = None
    patches = 0
    for i, q in enumerate(rows):
        if not q.start or not q.end or (clean and (not q.ok or q.changed() != q.edit)):
            last = None
            anchor.clear()
            continue
        if q.start != last:
            anchor.clear()
        last = q.end
        patches += q.edit
        if not q.changed():
            continue
        anchor.setdefault(q.start, (i, patches - q.edit))
        if q.end not in anchor:
            continue
        lo, p = anchor[q.end]
        for j, d in enumerate(diff):
            if j and patches == p:
                continue
            d[lo] += 1
            d[i + 1] -= 1

    def union(d):
        n = 0
        covered = set()
        for i, x in enumerate(d):
            n += x
            if n:
                covered.add(i)
        assert n == 0
        return covered

    return tuple(union(d) for d in diff)


def mark(run, receipts):
    rows = run.rows
    marks, stats = repeat(rows, receipts)
    z, _ = measure(run, "exact")
    marks["cycle"] = z["closed"]
    marks["scope"].update(range(len(rows)))
    marks["back"], marks["with_patch"] = reversals(rows)
    marks["clean_back"], _ = reversals(rows, True)
    for i, q in enumerate(rows):
        if q.changed():
            marks["move"].add(i)
        if q.edit:
            marks["patch"].add(i)
            if q.start and q.start == q.end:
                marks["flat"].add(i)
        if q.failed:
            marks["error"].add(i)
            if len(q.failed) == q.tools:
                marks["all_error"].add(i)
                if q.silent:
                    marks["silent_error"].add(i)
                if set(q.failed) == {"patch"}:
                    marks["bad_patch"].add(i)
        if not q.tools and not q.report and q.silent:
            marks["empty"].add(i)
        if q.start and q.end and q.start == q.end:
            marks["stationary"].add(i)
    marks["reversed_moves"] = marks["back"] & marks["move"]
    marks["reversed_patches"] = marks["back"] & marks["patch"]
    marks["narrow"] = (
        marks["clean_back"]
        | marks["silent_error"]
        | marks["stable_native_silent"]
        | marks["flat"]
        | marks["empty"]
    )
    marks["inclusive"] = (
        marks["back"]
        | marks["all_error"]
        | marks["exact"]
        | marks["flat"]
        | marks["empty"]
    )
    marks["outer"] = (
        marks["back"]
        | marks["error"]
        | marks["result_any"]
        | marks["flat"]
        | marks["empty"]
    )
    marks["combined"] = marks["inclusive"] | marks["cycle"]
    marks["outer_combined"] = marks["outer"] | marks["cycle"]
    assert marks["narrow"] <= marks["inclusive"] <= marks["outer"]
    return marks, stats


def session(series):
    counts = defaultdict(Counter)
    for run, evidence in series:
        sets, c = mark(run, evidence)
        counts["audit"].update(c)
        for k, indices in sets.items():
            if indices:
                counts[k].update(mass(run.rows, indices))
                counts[k]["runs"] += 1
    return dict(counts)


def pool(pairs, async_mode=False):
    return pooled((g, session(prepared(events, async_mode))) for g, events in pairs)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("inputs", nargs="+")
    a.add_argument("--notices", action="store_true")
    opt = a.parse_args()
    try:
        report = pool(input_groups(opt.inputs), opt.notices)
    except Exception:
        raise SystemExit(
            "Cannot reduce supplied events. Verify local schema."
        ) from None
    print(json.dumps(report, sort_keys=True, indent=1))
