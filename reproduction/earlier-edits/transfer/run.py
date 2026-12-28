"""Build anonymous peer-visibility aggregates from the two pinned Longtail-SWE files."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import When, best, expanded, grade, prefix, scan, stops
from normalize import groups, process, user
from patches import Target
from roster import dataset


def batches(base, fold):
    data = []
    cnt = Counter()
    names = set()
    for panel in dataset(base, fold):
        cnt["tasks"] += 1
        trials = process(panel)
        if not trials:
            cnt["screened"] += 1
            continue
        row = next(iter(panel.values()))
        names.add(row["repo"])
        targets = {k: grade(panel[k], t) for k, t in trials.items()}
        cnt.update(
            included=1,
            same_user=len({user(t) for t in trials.values()}) == 1,
            same_version=len(
                {str(t["evaluation"].get("task_version")) for t in trials.values()}
            )
            == 1,
            any_target=any(isinstance(v, Target) for v in targets.values()),
        )
        data.append((panel, trials, targets))
    # Rotate tasks within the same repository if another case exists. Fall back
    # to a different repository. No selection on the receiving run's evidence.
    cnt["projects"] = len(names)
    yield cnt
    for i, (panel, trials, targets) in enumerate(data):
        a = next(iter(panel.values()))
        other = []
        for j, (p, t, d) in enumerate(data):
            if i == j:
                continue
            z = next(iter(p.values()))
            if not any(isinstance(w, Target) for w in d.values()):
                continue
            other.append((int(a["repo"] != z["repo"]), (j - i) % len(data), j))
        neg = []
        if other:
            diff, _, j = min(other)
            cnt["other_project_control" if diff else "same_project_control"] += 1
            neg = [v for v in data[j][2].values() if isinstance(v, Target)]
        yield panel, trials, targets, neg


def timepoint(c, name, first, start, indices):
    if first is None or first > start:
        return
    c[name] += 1
    c[name + "_question"] += int(first == 0)
    after = sum(k > first for k in indices[1:])
    c[name + "_early"] += int(after > 0)
    c[name + "_later"] += after


def calculate(panel, trials, targets, neg, key):
    row = panel[key]
    t = trials[key]
    arm = key[0]
    outcome = targets[key]
    seen = isinstance(outcome, Target)
    n = t["usage"]["model_calls"]
    solved = row["resolved"] == 1
    a = defaultdict(Counter)
    z = a["scope"]
    z.update(
        attempts=1,
        solved=solved,
        missing=row["resolved"] is None,
        matched=row["initial_statement_matches_release"] is True,
        calls=n,
        solved_calls=n if solved else 0,
        narrated=sum(e["type"] == "assistant_message" for e in t["events"]),
        terminal=sum(e["type"] == "final_message" for e in t["events"]),
        tool_calls=t["usage"]["tool_calls"],
        returns=sum(e["type"] == "tool_result" for e in t["events"]),
    )
    a["targets"]["supported" if seen else outcome] += 1
    if seen:
        a["targets"].update(
            substantive=outcome.strong,
            multi=len(outcome.paths) > 1,
            hunks=len(outcome.blocks),
        )
    seq = expanded(t)
    if seq is None:
        z.update(unsupported=1, unsupported_n=n)
        return a, None
    original = groups(t)
    z.update(
        parsed=1,
        orphan=sum(not q.matched for q in seq[:-1]),
        pure=sum(q.lookup for q in seq),
        adjacent=sum(x.lookup and y.lookup for x, y in zip(seq, seq[1:])),
        original_pure=sum(q.lookup for q in original),
        unconfirmed=sum(not q.full or not q.passed for q in seq[:-1]),
    )
    # A comparison requires a different raw run, task-local exact problem
    # statement agreement and a selected successful target. No same-run votes.
    peers = {
        k: v
        for k, v in targets.items()
        if k != key
        and isinstance(v, Target)
        and user(trials[k]) == user(t)
        and panel[k]["raw_trajectory_sha256"] != row["raw_trajectory_sha256"]
    }
    modes = dict(
        peer=list(peers.values()),
        same=[v for k, v in peers.items() if k[0] == arm],
        cross=[v for k, v in peers.items() if k[0] != arm],
        own=[outcome] if seen else [],
        released=[
            v
            for k, v in peers.items()
            if row["initial_statement_matches_release"] is True
            and panel[k]["initial_statement_matches_release"] is True
            and isinstance(t["evaluation"].get("task_version"), str)
            and bool(t["evaluation"]["task_version"])
            and trials[k]["evaluation"].get("task_version")
            == t["evaluation"].get("task_version")
        ],
        control=neg,
    )
    for k in ("peer", "released", "same", "cross", "own"):
        if modes[k]:
            z[k + "_runs"] += 1
    markers = stops(seq)
    first = markers["probable"]
    where = scan(user(t), seq, peers.values())
    more = scan(user(t), seq, modes["own"], first)
    extra = scan(user(t), seq, neg, first)
    scores = where | more | extra
    values = best([where[v] for v in modes["released"]])
    primary = modes["released"]
    for name, j in markers.items():
        locs, tail = prefix(seq, j)
        pre = a["stop_" + name]
        pre.update(
            found=j < n - 1,
            prior=j,
            source=len(locs),
            retained=bool(locs),
            later=max(len(locs) - 1, 0),
            solved_later=max(0, len(locs) - 1) if solved else 0,
            seq=len(tail),
            suffix=max(0, len(tail) - 1),
            possible=bool(primary),
            spare=len(locs) > 1,
        )
        if j < n - 1:
            pre.update(
                before=len(locs),
                before_later=max(0, len(locs) - 1),
                before_suffix=max(0, len(tail) - 1),
            )
        if j == first and name == "probable":
            pre.update(
                positive=int(len(locs) > 1),
                never=sum(not q.lookup for q in seq[:j]),
                spare_without_write=max(0, len(locs) - 1) if j == n - 1 else 0,
                patch_only=len(tail) > 1,
            )
        if primary:
            pre.update(eligible_calls=n, eligible_later=max(0, len(locs) - 1))
            for k in When.__slots__:
                timepoint(pre, k, getattr(values, k), j, locs)
    locs, tail = prefix(seq, first)
    old_locs, old_tail = prefix(original, first)
    assert set(old_locs) <= set(locs)
    smaller = a["narrow"]
    smaller.update(
        prior=first,
        source=len(old_locs),
        later=max(0, len(old_locs) - 1),
        suffix=max(0, len(old_tail) - 1),
    )
    if primary:
        smaller.update(eligible=1)
        for k in When.__slots__:
            timepoint(smaller, k, getattr(values, k), first, old_locs)
    for name, items in modes.items():
        c = a[name]
        if not items:
            continue
        w = best([scores[x] for x in items])
        c.update(
            eligible=1,
            targets=len(items),
            calls=n,
            solved=solved,
            eligible_spare=len(locs) > 1,
            later=max(0, len(locs) - 1),
        )
        for tag in When.__slots__:
            pos = getattr(w, tag)
            timepoint(c, tag, pos, first, locs)
            if pos is not None and pos <= first:
                c[tag + "_solved"] += solved
                if solved:
                    c[tag + "_solved_later"] += sum(i > pos for i in locs[1:])
                c[tag + "_suffix"] += sum(i > pos for i in tail[1:])
            if tag == "complete" and pos is not None:
                at = next((j for j, k in enumerate(locs) if k >= pos), None)
                if at is not None:
                    c.update(
                        checkpoint=1,
                        checkpoint_gain=len(locs) - at - 1,
                        checkpoint_early=at + 1 < len(locs),
                    )
            if name == "peer" and pos is not None:
                c[tag + "_ever"] += 1
    if primary:
        only = best(list(scan(user(t), seq, primary, first, True).values()))
        c = a["pure"]
        c["eligible"] += 1
        for tag in When.__slots__:
            timepoint(c, tag, getattr(only, tag), first, locs)
    # Forecasting deliberately supplied as a separate routine.
    return a, (
        key,
        user(t),
        seq,
        first,
        values,
        bool(primary),
        solved,
        row["instance_id"],
        row["repo"],
    )


def run(base, fold, extra=None):
    items = batches(base, fold)
    out = {"panel": next(items)}
    records = []
    pooled = defaultdict(lambda: defaultdict(Counter))
    missing = Counter()
    for panel, trials, targets, neg in items:
        for key in sorted(trials):
            a, record = calculate(panel, trials, targets, neg, key)
            table = out.setdefault(key[0], defaultdict(Counter))
            for sub, z in a.items():
                table[sub].update(z)
            if record and extra:
                records.append(extra(*record))
            if not record:
                missing[key[0]] += 1
                pooled[key[0]][panel[key]["repo"]].update(calls=a["scope"]["calls"])
            else:
                who = key[0]
                r = pooled[who][panel[key]["repo"]]
                r.update(
                    calls=a["scope"]["calls"],
                    solved=a["scope"]["solved"],
                    tasks=int(key[1] == 0),
                    later=a["stop_probable"]["later"],
                    spare=a["stop_probable"]["spare"],
                    eligible=a["released"]["eligible"],
                    complete=a["released"]["complete"],
                    early=a["released"]["complete_early"],
                    gain=a["released"]["complete_later"],
                    opportunity=a["released"]["checkpoint_gain"],
                )
    assert missing == (Counter() if fold == "dev" else Counter(opus=6))
    for who, project_counts in pooled.items():
        total = sum(x["calls"] for x in project_counts.values())
        z = out[who]["projects"]
        for key in ("gain", "later", "opportunity"):
            n = sum(x[key] for x in project_counts.values())
            z[key + "_positive"] = sum(bool(x[key]) for x in project_counts.values())
            z[key + "_largest"] = max(x[key] for x in project_counts.values())
            ratios = [
                (n - x[key]) / (total - x["calls"])
                for x in project_counts.values()
                if x["calls"] < total
            ]
            if ratios:
                z[key + "_min_ppm"] = round(min(ratios) * 1e6)
                z[key + "_max_ppm"] = round(max(ratios) * 1e6)
    return out, records


if __name__ == "__main__":
    assert len(sys.argv) == 3
    z, _ = run(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(z, indent=1, sort_keys=True))
