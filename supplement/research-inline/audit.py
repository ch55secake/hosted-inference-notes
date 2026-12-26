"""Passive parser for text-read groups on the two fixed Claude jobs."""

import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

from vectors import POLICIES, Read, decode, distinct, groups, render, wire

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-frontier"))
sys.path.insert(0, str(HERE.parent / "research-sleep"))
from identity import SYSTEMS, category, read_ids, tags
from timers import calls, evidence, has_side_agent, results, utc

WIDTHS = (2, 4, 8, 16)


def discard(d):
    for k in ("reasoning_content", "thinking", "message"):
        d.pop(k, None)
    return d


def background(step):
    for c in calls(step):
        if c.get("function_name") != "Bash":
            continue
        if (c.get("arguments") or {}).get("run_in_background"):
            return True
        for r in results(step):
            if r.get("source_call_id") == c.get("tool_call_id"):
                m = evidence(r)[2]
                if (
                    m.get("backgroundTaskId") is not None
                    or m.get("backgroundOutputPath") is not None
                ):
                    return True
    return False


def request(c):
    a = c.get("arguments")
    if (
        not isinstance(a, dict)
        or "file_path" not in a
        or set(a) - {"file_path", "offset", "limit"}
        or any(a[k] is None for k in ("offset", "limit") if k in a)
    ):
        raise ValueError("unknown read form")
    return Read(c.get("tool_call_id"), a["file_path"], a.get("offset"), a.get("limit"))


def entries(step):
    """Only after grouping, recover the relevant raw response fields in memory."""
    out = {}
    for r in results(step):
        key = r.get("source_call_id")
        out[key] = None if key in out else r
    return out


def recover(group, lookup, policy):
    """Rebuild all receipts, checking the actual ordered logical calls by ID."""
    items = []
    for r in distinct(group):
        result = lookup.get(r.key)
        if not result:
            return False
        obj = evidence(result)[2].get("file")
        if not isinstance(obj, dict):
            return False
        items.append([r.key, obj.get("totalLines"), obj.get("content")])
    try:
        values = decode(group, items, whole_only=policy in ("whole", "path"))
    except (TypeError, ValueError):
        return False
    for r in group:
        observation = lookup.get(r.key)
        if not observation:
            return False
        content, m, raw = render(r, *values[r.key])
        extra, metadata, info = evidence(observation)
        if (
            (
                "tool_result_is_error" in extra
                and extra["tool_result_is_error"] is not False
            )
            or ("is_error" in metadata and metadata["is_error"] is not False)
            or set(metadata) - {"raw_tool_result", "tool_use_result", "is_error"}
            or set(extra) - {"tool_result_metadata", "tool_result_is_error"}
            or content != observation.get("content")
            or wire(info) != wire(m)
            or raw != metadata.get("raw_tool_result")
        ):
            return False
    return True


def charge(packets, lookup, policy):
    """Relative to one request and one content load for every logical Read."""
    counts = Counter()
    for group in packets:
        n = len(group)
        if n == 1:
            continue
        counts["attempts"] += 1
        counts["grouped"] += n
        reps = distinct(group)
        loads = (
            len({r.path for r in reps}) if policy in ("path", "shared") else len(reps)
        )
        if recover(group, lookup, policy):
            counts["accepted"] += 1
            counts["restored"] += n
            counts["saved"] += n - 1
            counts["load_saved"] += n - loads
        else:
            counts["rejected"] += 1
            counts["fallback"] += n
            counts["saved"] -= 1
            counts["load_saved"] -= loads
    return counts


def process(steps):
    c = Counter(trials=1)
    side = any(map(has_side_agent, steps))
    ts = [utc(s.get("timestamp")) for s in steps]
    clock = None in ts or ts != sorted(ts)
    bg = any(map(background, steps))
    c["side"] = int(side)
    c["clock"] = int(clock)
    c["background"] = int(bg)
    for step in steps:
        if step.get("source") != "agent":
            continue
        tools = calls(step)
        n = sum(t.get("function_name") == "Read" for t in tools)
        c["tools"] += len(tools)
        c["reads"] += n
        if not n:
            continue
        c["read_steps"] += 1
        if n == 1 or n != len(tools):
            c["singleton" if n == 1 else "mixed"] += n
            continue
        c["pure_steps"] += 1
        if side or clock:
            c["guard"] += n
            continue
        try:
            reads = [request(t) for t in tools]
            if len({r.key for r in reads}) != n:
                raise ValueError("duplicate ID")
        except ValueError:
            c["unsupported"] += n
            continue
        c["candidate"] += n
        c["candidate_steps"] += 1
        c["whole"] += sum(r.whole for r in reads)
        c["without_single_inference"] += n * (step.get("llm_call_count") != 1)
        plans = {(w, p): groups(reads, p, w) for w in WIDTHS for p in POLICIES}
        lookup = entries(step)
        for (w, p), packets in plans.items():
            for field, value in charge(packets, lookup, p).items():
                c[w, p, field] += value
    assert c["reads"] == sum(
        c[k] for k in ("singleton", "mixed", "guard", "unsupported", "candidate")
    )
    c["trials_with_read"] = int(c["reads"] > 0)
    c["trials_with_candidate"] = int(c["candidate"] > 0)
    for w in WIDTHS:
        for p in POLICIES:
            c[w, p, "trials_saved"] = int(c[w, p, "saved"] > 0)
            c[w, p, "trials_rejected"] = int(c[w, p, "rejected"] > 0)
    return c


def cohort(root, split):
    approved = {SYSTEMS[k]: k for k in ("S", "O")}
    cases = {k: {} for k in approved.values()}
    names = tags(split)
    for job, meta in read_ids(split):
        model = job["model_name"]
        if model not in approved or category(job, meta) != "consistent":
            continue
        assert job["agent_name"] == "claude-code" and job["agent_version"] == "2.1.354"
        data = (root / "atif" / split / model / (job["id"] + ".json")).read_bytes()
        assert sha256(data).hexdigest() == meta["sha256"]
        doc = json.loads(data, object_hook=discard)
        c = process(doc["steps"])
        cases[approved[model]].setdefault(names.index(job["task_name"]), []).append(c)
    return cases
