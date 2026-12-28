"""When could a linked host show a tracked revision before a final answer?"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "core"))
from observe import foreground, get_tools, has_text, identify, name, readclock, valid

RULES = ("patch", "one", "two", "three", "five", "check", "review")
STEPS = {1: "one", 2: "two", 3: "three", 5: "five"}


@dataclass(frozen=True, slots=True)
class Event:
    start: object
    end: object
    ok: bool
    stop: bool
    ms: int | None
    patch: bool = False
    check: bool = False
    review: bool = False

    @property
    def changed(self):
        return bool(self.start and self.end and self.start != self.end)


def decision(event):
    m = event["message"]
    parts = event["parts"]
    tools = get_tools(parts)
    ok = not m.get("error") and not m.get("retry") and all(valid(t) for t in tools)
    end = not tools and ok and m.get("finish") == "stop" and has_text(parts)
    snaps = (m.get("snapshot") or {}) if event["linked"] is True else {}
    ticks = readclock(m)
    tests = [t for t in tools if identify(t) == "check"]
    reviews = [t for t in tools if identify(t) == "review"]

    def zero(t):
        meta = t["state"].get("metadata") or {}
        return (
            type(meta.get("exit")) is int
            and meta["exit"] == 0
            and (t["state"].get("input") or {}).get("background") in (None, False)
        )

    return Event(
        snaps.get("start"),
        snaps.get("end"),
        ok,
        end,
        ticks[3] - ticks[0] if ticks else None,
        len(tools) == 1 and name(tools[0]) == "patch",
        bool(tests) and all(foreground(t, "check") and zero(t) for t in tests),
        bool(reviews) and all(zero(t) for t in reviews),
    )


def stretches(events, wide=False):
    run = []
    for x in events:
        if x["kind"] != "assistant":
            if not wide or x["kind"] in ("user", "location-switched", "compaction"):
                if run:
                    yield tuple(run)
                run = []
        else:
            e = decision(x)
            run.append(e)
            if e.stop:
                yield tuple(run)
                run = []
    if run:
        yield tuple(run)


def triggers(events):
    """Only the observed prefix enters each decision to notify."""
    seen = set()
    pending = None
    stable = 0
    for i, q in enumerate(events):
        if q.stop:
            return
        fire = []
        if q.ok and q.patch and q.changed:
            pending = q.end
            stable = 0
            fire.append("patch")
        elif pending and q.ok and pending == q.start == q.end:
            stable += 1
            if stable in STEPS:
                fire.append(STEPS[stable])
            if q.check:
                fire.append("check")
            if q.review:
                fire.append("review")
        else:
            pending = None
            stable = 0
        for rule in fire:
            if rule not in seen:
                yield rule, i
                seen.add(rule)


def outcome(run, i):
    """The first different observed endpoint vetoes uninterrupted stability."""
    ref = run[i].end
    assert ref
    rest = run[i + 1 :]
    reported = run[-1].stop
    states = [x for q in rest for x in (q.start, q.end)]
    changed = any(x and x != ref for x in states)
    incomplete = not all(states)
    if changed:
        return ("reverted" if reported and run[-1].end == ref else "changed"), None
    if incomplete:
        return "gap", None
    if not reported:
        return "interrupt", None
    if any(q.ms is None for q in rest):
        return "stable", None
    whole = sum(q.ms for q in rest)
    return "stable", (whole, whole - rest[-1].ms, len(rest) - 1)


def empirical(v):
    v = sorted(v)
    # Discrete quantiles using the lower inverse of the empirical CDF.
    if not v:
        return {"n": 0}
    return dict(
        n=len(v),
        total=sum(v),
        max=max(v),
        p25=v[(len(v) - 1) // 4],
        p50=v[(len(v) - 1) // 2],
        p75=v[(3 * len(v) - 1) // 4],
    )


def pool(items):
    base = Counter()
    counts = {k: Counter() for k in RULES}
    times = defaultdict(list)
    projects = defaultdict(Counter)
    sessions = defaultdict(Counter)
    for ident, (group, runs) in enumerate(items):
        base["sessions"] += 1
        projects[group]["sessions"] += 1
        for run in runs:
            total_ms = sum(q.ms or 0 for q in run)
            marked = dict(triggers(run))
            base.update(
                stretches=1,
                calls=len(run),
                reports=run[-1].stop,
                ms=total_ms,
                untimed=sum(q.ms is None for q in run),
                changes=sum(q.changed for q in run),
                changed_runs=any(q.changed for q in run),
                edited="patch" in marked,
                completed=run[-1].stop and "patch" in marked,
            )
            projects[group].update(calls=len(run), ms=total_ms)
            for key, i in marked.items():
                c = counts[key]
                verdict, v = outcome(run, i)
                c.update(notices=1, reported=run[-1].stop)
                c[verdict] += 1
                for cap in (projects[group], sessions[ident]):
                    cap[key + "_total"] += 1
                    cap[key + "_current"] += int(verdict == "stable")
                if v:
                    whole, prior, n = v
                    times[key].append(v)
                    c.update(
                        more=int(n > 0),
                        minute=int(whole >= 60000),
                        prior_minute=int(prior >= 60000),
                        ten=int(whole >= 10000),
                        prior_ten=int(prior >= 10000),
                        half=int(whole >= 30000),
                        prior_half=int(prior >= 30000),
                    )
                    projects[group][key + "_ms"] += whole
                    sessions[ident][key + "_ms"] += whole
    base["projects"] = len(projects)
    data = {"scope": dict(base)}
    for k, c in counts.items():
        for label, boxes in (("project", projects), ("session", sessions)):
            x = [b[k + "_total"] for b in boxes.values() if b[k + "_total"]]
            c[label + "s"] = len(x)
            c[label + "_max"] = max(x, default=0)
            c[label + "_max_ms"] = max(
                (b[k + "_ms"] for b in boxes.values()), default=0
            )
        for field, j in (("ms", 0), ("before", 1), ("steps", 2)):
            c[field] = empirical(z[j] for z in times[k])
        data[k] = dict(c)
    return data


def source(path):
    with path.open("rb") as f:
        for line in f:
            yield json.loads(line)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--wide", action="store_true")
    ap.add_argument("sessions", nargs="+", metavar="GROUP=JSONL")
    args = ap.parse_args()
    inputs = []
    for arg in args.sessions:
        group, p = arg.split("=", 1)
        inputs.append((group, stretches(source(Path(p)), args.wide)))
    print(json.dumps(pool(inputs), indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
