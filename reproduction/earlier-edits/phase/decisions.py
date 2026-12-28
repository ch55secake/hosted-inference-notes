"""Read archived OpenCode text-phase labels and assess conditional predictions."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "preview"))
from host import Event, decision, empirical, outcome, source
from observe import readclock


def first(parts):
    for p in parts:
        if p["type"] == "tool":
            return None
        if p["type"] == "text" and (p.get("text") or "").strip():
            ph = (p.get("native") or {}).get("phase")
            return ph if ph in ("commentary", "final_answer") else "unknown"
    return None


def scan(parts):
    for p in parts:
        if p["type"] == "tool":
            return False
        if first([p]) == "final_answer":
            return True
    return False


@dataclass(frozen=True, slots=True)
class Sample:
    event: Event
    phase: str | None
    tools: bool
    mixed: bool
    scanned: bool
    anywhere: bool
    stream: int | None
    total: int | None


def project(v):
    parts = v["parts"]
    txt = first(parts)
    mixed = bool(txt) and any(
        p["type"] == "text" and (p.get("text") or "").strip() and first([p]) != txt
        for p in parts
    )
    times = readclock(v["message"])
    return Sample(
        decision(v),
        txt,
        any(p["type"] == "tool" for p in parts),
        mixed,
        scan(parts),
        any(first([p]) == "final_answer" for p in parts),
        times[2] - times[1] if times else None,
        times[3] - times[1] if times else None,
    )


def cuts(events):
    segment = []
    for v in events:
        if v["kind"] == "assistant":
            q = project(v)
            segment.append(q)
            if not q.event.stop:
                continue
        if segment:
            yield segment
        segment = []
    if segment:
        yield segment


def alerts(items):
    """One signal per rule and stretch, conditional on a prior native change."""
    seen = set()
    last = None
    for i, a in enumerate(items):
        e = a.event
        if last and e.start == last and a.phase:
            flags = ["text"]
            if a.phase == "final_answer":
                flags.append("phase")
            if a.scanned:
                flags.append("scan")
            for name in flags:
                if name not in seen:
                    yield name, i
                    seen.add(name)
        if e.stop:
            return
        if e.ok and e.changed and e.patch:
            last = e.end
        elif not (last and e.ok and e.start == last == e.end):
            last = None


def bucket():
    return defaultdict(Counter), defaultdict(list)


def tick(store, name, a):
    c, t = store
    z = c[name]
    z.update(
        count=1,
        report=a.event.stop,
        tool=a.tools,
        mixed=a.mixed,
        comment=a.phase == "commentary",
        final=a.phase == "final_answer",
        unknown=a.phase == "unknown",
    )
    if a.event.stop and a.stream is not None:
        t[name].append((a.stream, a.total))


def ingest(store, items):
    c, _ = store
    for a in items:
        tick(store, "all", a)
        if a.phase:
            tick(store, "text", a)
        if a.phase == "final_answer":
            tick(store, "phase", a)
        if a.phase == "commentary":
            tick(store, "comment", a)
        if a.scanned:
            tick(store, "scan", a)
        if a.anywhere:
            tick(store, "any", a)
    run = [a.event for a in items]
    for name, i in alerts(items):
        key = "patch_" + name
        tick(store, key, items[i])
        # At the trigger we only know the starting state. Include the entire
        # current decision in the stability test, not in a claimed lead.
        marker = Event(run[i].start, run[i].start, True, False, 0)
        verdict, _ = outcome([marker] + run[i:], 0)
        q = c[key]
        q[verdict] += 1
        q["current_stop"] += int(verdict == "stable" and run[i].stop)


def pool(rows):
    combined = bucket()
    groups = defaultdict(bucket)
    sessions = 0
    for g, s in rows:
        sessions += 1
        for items in cuts(s):
            ingest(combined, items)
            ingest(groups[g], items)
    cnt, t = combined
    out = {"scope": dict(sessions=sessions, projects=len(groups))}
    for key in (
        "all",
        "text",
        "phase",
        "comment",
        "patch_text",
        "patch_phase",
        "scan",
        "any",
        "patch_scan",
    ):
        z = cnt[key]
        vals = t[key]
        a = dict(z)
        for field, j in (("stream", 0), ("envelope", 1)):
            a[field] = empirical(r[j] for r in vals)
        a["projects"] = sum(1 for c, _ in groups.values() if c[key]["count"])
        a["maximum"] = max((c[key]["count"] for c, _ in groups.values()), default=0)
        a["project_errors"] = sum(
            1 for c, _ in groups.values() if c[key]["count"] > c[key]["report"]
        )
        out[key] = a
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("sessions", nargs="+", metavar="GROUP=JSONL")
    args = ap.parse_args()
    jobs = []
    for x in args.sessions:
        key, f = x.split("=", 1)
        jobs.append((key, source(Path(f))))
    print(json.dumps(pool(jobs), indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
