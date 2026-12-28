"""Rebuild the two Terminal-Bench comparisons from the screened, pinned archive.

Supply local job and phase tables or directories and an existing ATIF cache.
No paths or commands contained in a trajectory are followed.
"""

import json
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from uuid import UUID

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "core"), str(ROOT / "transfer")]
import grammar
import lexical
from paired import Attempt, aggregate
from panel import MEASURES, OBJECTS, TASKS
from query import WRITER
from recipient import Choice, count
from roster import guard
from sensitivity import allpairs
from source import durations, records

SYSTEMS = {
    "claude-sonnet-5-6": ("sonnet_56", "anthropic", "claude-code", "2.1.354"),
    "claude-opus-5-6": ("opus_56", "anthropic", "claude-code", "2.1.354"),
    "gpt-6.3-astra": ("astra_63", "openai", "codex", "0.177.1"),
}


def digest(b):
    return sha256(b).hexdigest()


def pin(v):
    return digest(json.dumps(v, sort_keys=True, separators=(",", ":")).encode())


def roster(jobs, phases):
    group = defaultdict(list)
    for r in records(jobs):
        label, mid = r["task_name"], r["model_name"]
        if mid in SYSTEMS and digest(label.encode()) in TASKS:
            uid = r["id"]
            assert str(UUID(uid)) == uid and r["reward"] in (0, 1)
            group[label, mid].append((uid, int(r["reward"])))
    assert len(group) == 120 and all(len(g) == 5 for g in group.values())
    times = durations(phases, group)
    inventory = []
    for (label, mid), ids in group.items():
        for rank, (uid, grade) in enumerate(
            sorted(ids, key=lambda pair: digest(pair[0].encode()))
        ):
            inventory.append((uid, mid, label, grade, times[uid], rank))
    assert len(set(v[0] for v in inventory)) == 600
    assert pin(sorted(v[:-1] for v in inventory)) == MEASURES
    return sorted(inventory)


def cache(rows, folder):
    root = folder.resolve(strict=True)

    def local(uid, model):
        p = root / model / (uid + ".json")
        assert p.is_file() and not p.is_symlink() and p.resolve() == p
        assert 0 < p.stat().st_size < 50_000_000
        return p.read_bytes()

    hashes = [(uid, digest(local(uid, model))) for uid, model, *_ in rows]
    assert pin(hashes) == OBJECTS
    for row, (key, expected) in zip(rows, hashes, strict=True):
        uid, mid, task, grade, us, rank = row
        raw = local(uid, mid)
        assert key == uid and digest(raw) == expected
        doc = json.loads(raw)
        who, provider, name, version = SYSTEMS[mid]
        meta = doc["agent"]
        assert (meta["name"], meta["version"]) == (name, version)
        agents = [s for s in doc["steps"] if s["source"] == "agent"]
        assert agents
        labels = (mid, provider + "/" + mid)
        if meta["model_name"] not in labels or any(
            s.get("model_name") not in labels for s in agents
        ):
            continue
        yield who, task, rank, grade, us, name == "claude-code", doc["steps"]


def describe(c, claude):
    args = c.get("arguments") or {}
    if not isinstance(args, dict):
        args = {}
    tool = c["function_name"]
    text = None
    if claude and tool == "Bash":
        text = args.get("command")
        arg = {k: args[k] for k in ("command", "workdir") if k in args}
        act = grammar.classify(dict(function_name="exec_command", arguments=arg))
    else:
        act = grammar.classify(c)
        if not claude and tool in grammar.EXEC and not args.get("shell"):
            text = args.get("cmd", args.get("command"))
    shape = lexical.native(c, act, claude, text)
    extra = (
        "code" in shape.labels
        and type(text) is str
        and bool(WRITER.search(text[:131072]))
    )
    return act, shape, extra


def positions(steps, claude):
    out = []
    seen = set()
    for i, s in enumerate(steps):
        if s["source"] != "agent":
            continue
        x = s.get("extra") or {}
        if claude:
            if x.get("is_sidechain") is True or x.get("agent_id"):
                continue
            assert x.get("is_sidechain") is False
        else:
            key = x.get("api_call_id")
            assert s["llm_call_count"] == 1 and key and key not in seen
            seen.add(key)
        out.append(i)
    return out


def classify(s, adjacent, claude):
    calls = s.get("tool_calls") or []
    results = (s.get("observation") or {}).get("results") or []
    ids = [v.get("tool_call_id") for v in calls]
    supported = (
        bool(calls)
        and all(isinstance(x, str) and x for x in ids)
        and len(ids) == len(set(ids))
        and Counter(ids) == Counter(r.get("source_call_id") for r in results)
        and all(r.get("content") for r in results)
    )
    desc = [describe(c, claude) for c in calls] if supported else []
    lookup = supported and all(shape.pure for _, shape, _ in desc)
    edit = supported and all(act.update for act, _, _ in desc)
    some = any(act.update for act, _, _ in desc)
    write = any(
        act.name
        in ("native_write", "native_edit", "native_patch_write", "native_patch_update")
        for act, _, _ in desc
    )
    mut = any("mutation" in shape.labels for _, shape, _ in desc)
    probable = mut or any(a.mutation or extra for a, _, extra in desc)
    assert not lookup or not (some or write or mut)
    m = s["metrics"]
    out, prompt, read = (
        m["completion_tokens"],
        m["prompt_tokens"],
        m.get("cached_tokens") or 0,
    )
    assert (
        all(type(x) is int and x >= 0 for x in (out, prompt, read)) and read <= prompt
    )
    return Choice(
        supported,
        adjacent,
        lookup,
        edit,
        some,
        write,
        mut,
        len(calls),
        out,
        prompt - read,
        prompt,
    ), probable


def project(steps, claude, task, grade, us):
    ps = positions(steps, claude)
    choices = []
    first = len(ps) - 1
    for j, i in enumerate(ps):
        adj = j + 1 < len(ps) and ps[j + 1] == i + 1
        q, marked = classify(steps[i], adj, claude)
        if marked:
            first = min(j, first)
        choices.append(q)
    assert choices and type(us) is int and us > 0
    usage = dict(
        calls=len(ps),
        out=sum(c.output for c in choices),
        input=sum(c.prompt for c in choices),
        uncached=sum(c.uncached for c in choices),
        ms=round(us / 1000),
    )
    return count(choices), Attempt(
        task, "ok", task, "pinned", grade, usage, {"probable": first}
    )


def recipients(table):
    z = Counter(tasks=len(table))
    for row in table.values():
        z.update(row)
    for metric in (
        "suffix",
        "edit_n",
        "mutation_n",
        "write_n",
        "edit_out",
        "suffix_out",
        "some_n",
    ):
        den = "out" if metric.endswith("_out") else "n"
        z[metric + "_positive_tasks"] = sum(bool(row[metric]) for row in table.values())
        z[metric + "_max_task"] = max(row[metric] for row in table.values())
        z[metric + "_mean_ppm"] = round(
            1e6 * sum(row[metric] / row[den] for row in table.values()) / len(table)
        )
        v = [(z[metric] - row[metric]) / (z[den] - row[den]) for row in table.values()]
        z[metric + "_lo_ppm"] = round(1e6 * min(v))
        z[metric + "_hi_ppm"] = round(1e6 * max(v))
    return z


def run(jobs, phases, folder):
    rows = roster(jobs, phases)
    tasks = sorted({r[2] for r in rows})
    ledger = defaultdict(lambda: defaultdict(dict))
    sources = defaultdict(lambda: defaultdict(Counter))
    totals = defaultdict(Counter)
    for who, task, rank, grade, us, cl, steps in cache(rows, folder):
        v, a = project(steps, cl, task, grade, us)
        sources[who][task].update(v)
        ledger[who][task][rank] = a
        totals[who].update(
            attempts=1,
            scored=1,
            marked=a.marks["probable"] < v["n"] - 1,
            passes=grade,
            calls=v["n"],
            out=v["out"],
            agent_us=us,
        )
    common = {t for t in tasks if all(len(x.get(t, {})) == 5 for x in ledger.values())}
    assert len(tasks) == 40 and len(common) == 36 and len(ledger) == 3
    outside = {}
    pairs = {}
    for who, table in sources.items():
        outside[who + "_all"] = recipients(table)
        outside[who + "_common"] = recipients(
            {t: table[t] for t in tasks if t in common}
        )
        groups = []
        for t in tasks:
            missing = Attempt(t, "not_in_release", "", "", 0, {}, {})
            groups.append([ledger[who].get(t, {}).get(i, missing) for i in range(5)])
        z = totals[who]
        z["complete_tasks"] = sum(len(g) == 5 for g in ledger[who].values())
        pairs[who] = dict(
            scope=z,
            first=aggregate(groups),
            second=aggregate(groups, idx=(2, 3)),
            all=allpairs(groups),
        )
    for key, value in [("external", outside), ("transfer_pairs", pairs)]:
        truth = json.loads((ROOT / "outcomes" / (key + ".json")).read_bytes())
        assert json.loads(json.dumps(value)) == truth, key
        print("Matched", key)


if __name__ == "__main__":
    guard()
    if len(sys.argv) != 4:
        sys.exit("Supply jobs, phases and the ATIF directory")
    try:
        run(*(Path(p) for p in sys.argv[1:]))
    except Exception:
        sys.exit(
            "Input verification or replay failed. Check inventories and the cache layout."
        )
