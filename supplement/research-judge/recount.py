"""Independent joins, grouped replay and exhaustive verification of the ceilings."""

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path

from fetch import HERE, MODEL, cases, check
from panels import expect, jobs, zero_labels
from receipts import TOOLS, independent
from verify import same, verified


def statuses(events, tally):
    seen = set()
    events_done = set()
    shell = {}
    output = []
    for kind, uid, value in events:
        if kind == "tool":
            check(uid not in seen, "duplicate request")
            seen.add(uid)
            if value in TOOLS:
                shell[uid] = value
                tally[value] += 1
        else:
            check(uid in seen and uid not in events_done, "unmatched receipt")
            events_done.add(uid)
            if uid in shell:
                status = independent(value)
                tally[status.kind] += 1
                tally["nonzero"] += status.code is not None and status.code != 0
                output.append(status)
    check(events_done == seen, "unanswered call")
    return output


def native_events(blob):
    previous = -1
    for line in blob.splitlines():
        ordinal = int(re.search(rb'"ordinal":([0-9]+)', line[:120])[1])
        check(ordinal > previous, "non-chronological ordinal")
        previous = ordinal
        if (
            b'"type":"function_call"' not in line[:180]
            and b'"type":"function_call_output"' not in line[:180]
        ):
            continue
        item = json.loads(line)
        p = item["payload"]
        if item["type"] != "response_item":
            continue
        if p["type"] == "function_call":
            yield ("tool", p["call_id"], p["name"])
        elif p["type"] == "function_call_output":
            yield ("receipt", p["call_id"], p["output"])


def zero(root, index, tally):
    grades = zero_labels(index)
    pins = json.loads((HERE / "sessions.json").read_bytes())
    panel = []
    for case in cases():
        g = []
        for i in range(1, 4):
            raw = (root / "astra" / case / f"run-{i}.jsonl").read_bytes()
            events = native_events(expect(raw, pins[case][i - 1][1]))
            g.append((statuses(events, tally), *grades[case, i]))
        panel.append(g)
    return panel


def atif_steps(blob, tally, order):
    history = []
    batches = []
    for s in json.loads(blob)["steps"]:
        if s["source"] != "agent":
            continue
        req = [("tool", v["tool_call_id"], v["function_name"]) for v in (s.get("tool_calls") or [])]
        obs = [
            ("receipt", v["source_call_id"], v.get("content"))
            for v in ((s.get("observation") or {}).get("results") or [])
        ]
        batch = statuses(req + obs, tally)
        ids = [u for _, u, name in req if name in TOOLS]
        order["multi_shell_steps"] += len(ids) > 1
        order["result_orders_different"] += ids != [u for _, u, _ in obs if u in ids]
        history.extend(batch)
        if codes := [v.code for v in batch if v.code is not None]:
            batches.append(codes)
    # After seeing the test results, assess unspecified within-step receipt order.
    left = 3
    lo = hi = 0
    for b in reversed(batches):
        take = min(left, len(b))
        lo += max(0, take - b.count(0))
        hi += min(take, len(b) - b.count(0))
        order["cut_completed_batch"] += take < len(b)
        left -= take
        if not left:
            break
    order["count_can_change"] += lo < hi
    order["alert_can_change"] += lo == 0 and hi > 0
    return history, range(int(lo > 0), int(hi > 0) + 1)


def terminal(root, tally):
    tasks, detail, ident = jobs()
    panel = []
    scenarios = []
    clean = []
    order = Counter()
    for task in tasks.values():
        g = []
        options = []
        for i in range(5):
            row = task[i]
            uid = row["id"]
            raw = (root / "atif" / "test" / MODEL / (uid + ".json")).read_bytes()
            h, possible = atif_steps(expect(raw, ident[uid]["sha256"]), tally, order)
            g.append((h, int(detail[uid]["grade"]), detail[uid]["agent_execution_us"]))
            options.append(possible)
        panel.append(g)
        if not any(t["retry_count"] for t in task.values()):
            clean.append(g)
        scenarios.append(list(product(*options)))
    values = []
    for trial in product(*scenarios):
        us = pass_count = retry_count = 0
        for grp, flags in zip(panel, trial, strict=True):
            m = len(grp)
            s = sum(y for _, y, t in grp)
            t = sum(time for _, y, time in grp)
            for f, (_, y, duration) in zip(flags, grp, strict=True):
                retry_count += f * (m - 1)
                pass_count += (s - y) if f else (m - 1) * y
                us += (m - 1) * duration + f * (t - duration)
        values.append([retry_count, pass_count, us])
    return (
        panel,
        clean,
        {"counts": dict(order), "post_hoc_possible_alert_assignments": sorted(values)},
    )


def one(g, key="normal"):
    # List of (status count, grade, microseconds).
    obs = []
    for history, y, t in g:
        stream = [
            h.code
            for h in history
            if h.kind == "direct"
            or (key != "direct" and h.kind == "wrapped")
            or (key == "unknown_error" and h.kind == "unknown")
        ]
        start = {"one": -1, "five": -5, "all": 0}.get(key, -3)
        obs.append((sum(code != 0 for code in stream[start:]), y, t))
    m = len(obs)
    total_time = sum(t for _, _, t in obs)
    total_pass = sum(y for _, y, _ in obs)
    # Grouped by first state. The additional charge is all durations except one's own.
    base = total_time * (m - 1)
    gate = base + sum(total_time - t for h, y, t in obs if h)
    reliable = base + sum(total_time - t for h, y, t in obs if not y)
    winners = total_pass * (m - 1)
    flagged = sum(1 for h, y, _ in obs if h)
    a = sum(y for h, y, _ in obs if h)
    gain = flagged * total_pass - m * a
    fewer = sum(
        sum(z for j, z, _ in obs if j < h) + y * (sum(j >= h for j, _, _ in obs) - 1)
        for h, y, _ in obs
    )
    return {
        "first": (base, winners),
        "replace": (gate, winners + gain),
        "clear": (gate, winners + gain),
        "reliable": (reliable, winners + total_pass * (m - total_pass)),
        "fewer": (gate, fewer),
        "always_fewer": (2 * base, fewer),
        "margin": (flagged, total_pass, a),
        "gate_retries": flagged * (m - 1),
    }


def windows(panel, results):
    for k, row in results["sensitivity"].items():
        tables = [one(grp, k) for grp in panel]
        freq = Counter(t["margin"] for t in tables)
        check(row["cells"] == [[*x, n] for x, n in sorted(freq.items())], "window cells")
        check(sum(t["replace"][0] for t in tables) == row["policy"]["usec"], "window duration")
    tables = [one(grp) for grp in panel]
    for k, policy in results["policies"].items():
        if k in tables[0]:
            check(policy["usec"] == sum(t[k][0] for t in tables), "rule duration")
            check(policy["wins"] == sum(t[k][1] for t in tables), "rule wins")
    return tables


def ceilings(groups, claimed):
    # Collapse each task by state, then accumulate N_a*S_b - S_a*N_b.
    # Exhaustively check every subset of the positive-gain first states.
    m = len(groups[0])
    base_t = (m - 1) * sum(t for g in groups for h, y, t in g)
    base_w = (m - 1) * sum(y for g in groups for h, y, t in g)
    for space, bound in claimed.items():
        diff = Counter()
        priced = Counter()
        starts = Counter()
        for task, g in enumerate(groups):
            obs = defaultdict(list)
            for slot, (hist, y, t) in enumerate(g):
                last = tuple(e.code for e in hist if e.code is not None)[-3:]
                key = {
                    "slot": (task, slot),
                    "task_codes": (task, last),
                    "count": sum(code != 0 for code in last),
                }[space]
                obs[key].append((y, t))
            total = sum(t for hist, y, t in g)
            for a, r in obs.items():
                priced[a] += len(r) * total - sum(t for y, t in r)
                starts[a] += len(r) * (m - 1)
                for b, s in obs.items():
                    diff[a, b] += len(r) * sum(y for y, t in s) - len(s) * sum(y for y, t in r)
        extra = Counter()
        for (a, _), delta in diff.items():
            if delta > 0:
                extra[a] += delta
        check(
            len(priced) == bound["states"] and len(extra) == bound["useful_states"],
            "first state support",
        )
        check(sum(extra.values()) == bound["max_gains"], "attainable gain")
        if extra:
            same(
                bound["cheapest_increment_seconds"],
                min(priced[k] / extra[k] for k in extra) / 10**6,
            )
        candidates = list(extra)
        best = (Fraction(base_t, base_w), 0, 0, 0)
        for k in range(len(candidates)):
            for subset in combinations(candidates, k + 1):
                cost = sum(priced[key] for key in subset)
                gain = sum(extra[key] for key in subset)
                r = sum(starts[key] for key in subset)
                best = min(best, (Fraction(base_t + cost, base_w + gain), r, cost, gain))
        check(
            best[1:] == (bound["best_retries"], bound["best_added_usec"], bound["best_gains"]),
            "best policy",
        )
        same(float(best[0]) / 10**6, bound["best_seconds_per_success"])


def resamples(tables, n, claimed):
    # Multinomial task counts via uniform indices. Exact integer totals and rational times.
    rng = random.Random(342026)
    gains = defaultdict(list)
    ratios = defaultdict(list)
    size = len(tables)
    fields = [k for k in claimed if k in tables[0]]
    for _ in range(10000):
        idx = Counter(int(rng.random() * size) for _ in range(size))
        t = {k: sum(rep * tables[i][k][0] for i, rep in idx.items()) for k in fields}
        w = {k: sum(rep * tables[i][k][1] for i, rep in idx.items()) for k in fields}
        buys = sum(rep * tables[i]["gate_retries"] for i, rep in idx.items())
        t["blind_time"] = t["replace"]
        t["blind_starts"] = t["first"] * Fraction(buys + n, n)
        w["blind_time"] = w["blind_starts"] = w["first"]
        for k in claimed:
            gains[k].append((w[k] - w["first"]) / n)
            if w[k] and w["first"]:
                ratios[k].append((Fraction(t[k], w[k]) - Fraction(t["first"], w["first"])) / 10**6)
    for k, row in claimed.items():
        z = sorted(gains[k])
        check([z[249], z[-251]] == row["rate_change"], "bootstrap rate")
        check(10000 - len(ratios[k]) == row["undefined"], "undefined replicates")
        if not row["undefined"]:
            v = sorted(ratios[k])
            same(row["time_per_pass_change"][0], v[249])
            same(row["time_per_pass_change"][1], v[-251])


def recount(primary, index, transfer):
    reported = verified()
    tc = Counter()
    terminal_data, clean, order = terminal(transfer, tc)
    zc = Counter()
    zero_data = zero(primary, index, zc)
    for key, panel, tally in (("zero", zero_data, zc), ("terminal", terminal_data, tc)):
        row = reported[key]
        check(all(row["receipts"][k] == v for k, v in tally.items()), "status census")
        tables = windows(panel, row)
        ceilings(panel, row["post_hoc_ceiling"])
        resamples(tables, row["pairs"], row["resampling"])
    check(
        len(clean) == reported["terminal"]["post_hoc_no_platform_retry"]["tasks"],
        "prior retry task selection",
    )
    for k in ("first", "replace"):
        r = reported["terminal"]["post_hoc_no_platform_retry"][k]
        check(
            tuple(map(sum, zip(*(one(g)[k] for g in clean), strict=True)))
            == (r["usec"], r["wins"]),
            "retry exclusion",
        )
    return json.dumps(order, sort_keys=True, indent=2) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("zero", type=Path)
    p.add_argument("index", type=Path)
    p.add_argument("terminal", type=Path)
    p.add_argument(
        "--write", action="store_true", help="create the post hoc within-step order audit"
    )
    args = p.parse_args()
    result = recount(args.zero, args.index, args.terminal)
    target = HERE / "order.json"
    if args.write and not target.exists():
        target.write_text(result)
    check(result == target.read_text(), "source order audit changed")
    print(
        "Independent status join, grouped calculation, bootstrap and exhaustive policy ceiling agree"
    )
