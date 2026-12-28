"""Count foreground wait returns on local projections. No command is replayed."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flow"))
from reader import get_tools, input_groups, project, shell


def interval(part):
    t = part.get("time") or {}
    a, b = t.get("ran"), t.get("completed")
    if type(a) is int and type(b) is int and 0 <= a < b:
        return a, b
    return None


def overlap(intervals):
    end = -1
    for a, b in sorted(intervals):
        if a < end:
            return True
        end = max(end, b)
    return False


def classify(inp):
    if "background" not in inp:
        return "absent"
    if inp["background"] is True:
        return "explicit"
    if inp["background"] is False:
        return "foreground"
    return "invalid"


def waitpart(inp, window):
    default = "timeout" not in inp
    wait = inp.get("timeout", 120000)
    valid = type(wait) is int and wait >= 0
    near = bool(valid and window and abs(window[1] - window[0] - wait) <= 1000)
    return Counter(
        n=1,
        default=default,
        configured=not default,
        valid=valid,
        clocked=bool(window),
        short=valid and wait <= 1000,
        near=near,
        near_default=default and near,
        near_configured=not default and near,
    )


def session(events):
    counts = defaultdict(Counter)
    pending = {}
    used = set()
    prior = None
    prior_any = False
    for ev in events:
        if ev["kind"] == "notice":
            m = ev["metadata"]
            name = m.get("shellID")
            if m.get("source") == "shell" and name in pending:
                flag, stopped = pending.pop(name)
                done = m.get("state") == "completed" and type(m.get("exit")) is int
                for category in ("running", flag + "_running"):
                    counts[category].update(
                        notice=1,
                        done=done,
                        failed=done and m["exit"] != 0,
                        after_stop=done and stopped,
                    )
            prior = None
            prior_any = False
            continue
        if ev["kind"] != "assistant":
            pending.clear()
            prior = None
            prior_any = False
            continue
        row = project(ev)
        tools = get_tools(ev["parts"])
        fg = []
        bg = 0
        known = []
        for part in tools:
            found = shell(part, 0)
            if not found or not found[1].standard:
                continue
            name, rec = found
            inp = part["state"].get("input") or {}
            flag = classify(inp)
            t = interval(part)
            if name is None:
                counts["receipts"][flag + "_exit"] += 1
                fg.append(t)
                known.append(rec)
            elif name:
                if name in used:
                    raise ValueError("repeated shell identity")
                used.add(name)
                counts["receipts"][flag + "_running"] += 1
                stamp = waitpart(inp, t)
                for category in ("running", flag + "_running"):
                    counts[category].update(stamp)
                pending[name] = (flag, False)
                known.append(rec)
                bg += 1
            else:
                counts["receipts"][flag + "_unknown"] += 1
        valid = [x for x in fg if x]
        tot = len(known)
        c = counts["steps"]
        c.update(
            n=1,
            ms=row.ms or 0,
            check=tot > 0,
            multiple=tot >= 2,
            multiple_ms=(row.ms or 0) if tot >= 2 else 0,
            multiple_only=tot >= 2 and tot == len(tools),
            two_exit=len(fg) >= 2,
            clocked=len(valid) >= 2,
            overlapping=overlap(valid),
            two_running=bg >= 2,
            mixed=bool(bg and fg),
            stops=row.report,
        )
        if row.report:
            for ident, (flag, seen) in pending.items():
                if not seen:
                    counts["running"]["pending_at_stop"] += 1
                    counts[flag + "_running"]["pending_at_stop"] += 1
                    pending[ident] = (flag, True)
        solitary = known[0] if len(fg) == len(tools) == 1 and row.ok else None
        c.update(adjacent_any=bool(prior_any and fg), solo=bool(solitary), adjacent=0)
        prior_any = bool(fg)
        if prior and solitary:
            c.update(
                adjacent=1,
                different=prior.command != solitary.command,
                after_pass=not prior.exit,
                different_pass=not prior.exit and prior.command != solitary.command,
            )
        prior = solitary
    return counts


def collect(groups):
    out = defaultdict(Counter)
    by_group = defaultdict(Counter)
    for g, events in groups:
        d = session(events)
        for name, c in d.items():
            if not c:
                continue
            out[name].update(c)
            out[name]["sessions"] += 1
            by_group[name][g] += 1
        for key in (
            "multiple",
            "two_exit",
            "overlapping",
            "two_running",
            "adjacent",
            "different_pass",
        ):
            n = d["steps"][key]
            if n:
                out[key].update(n=n, sessions=1)
                by_group[key][g] += n
    for key, c in out.items():
        c["projects"] = len(by_group[key])
    return dict(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("groups", nargs="+")
    args = p.parse_args()
    print(json.dumps(collect(input_groups(args.groups)), sort_keys=True, indent=1))
