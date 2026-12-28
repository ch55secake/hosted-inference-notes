"""Decompose labelled pairs from paper 84. Never run a recorded action."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from previous import activate

PRIOR = activate()


from evidence import expanded, stops, tokens_for_path
from normalize import equal_hash, process
from paired import attempt, compare
from patches import HEADER
from query import probable
from roster import dataset, guard
from signals import check, flags

FAMILIES = ("uninvoked", "write", "check", "look", "other", "last")
SUB = ("write", "check", "look", "other")
NAMES = {
    "primary": ((0, 1), {}),
    "left": ((0, 2), {}),
    "right": ((1, 2), {}),
    "success": ((0, 1), dict(both=True)),
    "ties": ((0, 1), dict(ties=True)),
}


@dataclass(frozen=True)
class Slot:
    family: str
    command: str = ""
    nz: bool = False
    success: bool = False
    test: bool = False
    red: bool = False
    green: bool = False
    hidden: bool = False
    match: bool = False
    piped: bool = False
    repeated: bool = False
    noinvoke: bool = False


def classify(q, r, paths, seen):
    txt = q.command
    write = probable(q)
    test = check(txt) or q.kind == "test_build"
    k = (
        "uninvoked"
        if not q.matched
        else "write"
        if write
        else "check"
        if test
        else "look"
        if q.kind in ("view", "search", "list")
        else "other"
    )
    x = r.get("exit_code")
    nz = type(x) is int and x != 0
    good = q.passed and q.matched
    red, green = flags(q.result) if test else (False, False)
    hidden = red and good
    err = r.get("error")
    none = (
        type(err) is dict and err.get("type") == "tool_call_not_invoked"
    ) or err == "{'type': 'tool_call_not_invoked'}"
    match = write and any(p in txt and rx.search(txt) for p, rx in paths.items())
    pipe = bool(re.search(r"\|[ \t]*(?:head|tail|grep|rg|tee|sed|cat|awk)\b", txt))
    repeat = bool(txt) and bool(q.result) and q.full and (txt, q.result) in seen
    if txt and q.result and q.full:
        seen.add((txt, q.result))
    return Slot(k, txt, nz, good, test, red, green, hidden, match, pipe, repeat, none)


def paths_for(row, t):
    if (
        not equal_hash(row)
        or t["normalization"].get("model_patch_changed_by_redaction") is not False
    ):
        return {}
    patch = row["model_patch"]
    if len(patch) > 524288:
        return {}
    out = {}
    for h in patch.split("\n"):
        if not h.startswith("diff --git "):
            continue
        m = HEADER.fullmatch(h)
        if not m or len(m[1]) > 512 or len(out) >= 128:
            return {}
        out[m[1]] = tokens_for_path(m[1])
    return out


def unpack(row, t):
    seq = expanded(t)
    if not seq:
        return []
    paths = paths_for(row, t)
    seen = set()
    rs = [r for r in t["events"] if r["type"] == "tool_result"]
    z = [classify(q, r, paths, seen) for q, r in zip(seq[:-1], rs, strict=True)] + [
        Slot("last")
    ]
    assert (
        next((i for i, q in enumerate(z) if q.family == "write"), len(z) - 1)
        == stops(seq)["probable"]
    )
    return z


def slices(rows, k):
    """Subsets use indices into a single run. Later events only enter retrospective masks."""
    end = len(rows) - 1
    masks = defaultdict(set)
    pre = range(k)
    after = range(k, end + 1)
    masks["post"].update(after)
    masks["pre"].update(pre)
    for i in after:
        q = rows[i]
        masks["family_" + q.family].add(i)
        if q.family != "last":
            for flag, y in (
                ("test", q.test),
                ("traced_test", q.test and q.nz),
                ("bad", not q.success),
                ("exit", q.nz),
                ("failed_write", q.nz and q.family == "write"),
                ("any_test_failure", q.test and (q.nz or q.red)),
                ("problem", q.nz or q.red),
                ("unpaired", q.noinvoke),
                ("duplicate", q.repeated),
                ("hidden", q.hidden),
                ("filtered", q.hidden and q.piped),
                ("signal", q.red),
                ("named", q.match),
                ("write_test", q.test and q.family == "write"),
                ("failed_action", (q.test or q.family == "write") and (q.nz or q.red)),
                ("opaque", q.family in ("other", "uninvoked")),
            ):
                if y:
                    masks[flag].add(i)

    def tail(name, base):
        where = masks[base]
        if where:
            masks[name].update(range(min(where), end))

    for name, base in (
        ("exit_tail", "exit"),
        ("adverse_tail", "failed_action"),
        ("test_tail", "any_test_failure"),
        ("error_tail", "bad"),
        ("opaque_tail", "opaque"),
    ):
        tail(name, base)
    for i in masks["any_test_failure"]:
        a = rows[i]
        edited = False
        for j in range(i + 1, end):
            b = rows[j]
            if b.test and b.success and not b.red:
                if edited:
                    masks["loose"].update(range(i, j))
                    break
                if a.command and a.command == b.command:
                    break
            if b.family == "write" and b.success:
                edited = True
        # A different command returning first does not close the exact request.
        edited = False
        for j in range(i + 1, end):
            b = rows[j]
            if a.command and b.command == a.command and b.success and not b.red:
                if edited:
                    masks["exact"].update(range(i, j))
                    if a.nz:
                        masks["exact_exit"].update(range(i, j))
                    if a.red and b.green:
                        masks["summary"].update(range(i, j))
                break
            if b.family == "write" and b.success:
                edited = True
    masks["uncertain"] = masks["adverse_tail"] | masks["opaque_tail"]
    assert len(masks["post"]) == sum(len(masks["family_" + k]) for k in FAMILIES)
    assert (
        masks["exact_exit"]
        <= masks["exact"]
        <= masks["test_tail"]
        <= masks["adverse_tail"]
    )
    return masks


def ledger(rows, idx):
    masks = slices(rows, idx)
    c = Counter({k: len(v) for k, v in masks.items()})
    c.update(
        calls=len(rows),
        has_write=idx < len(rows) - 1,
        matched=any(r.match for r in rows),
        initial=rows[idx].match,
        write_path=sum(r.match for r in rows),
    )
    for f in FAMILIES:
        bucket = masks["family_" + f]
        c["all_" + f] = sum(r.family == f for r in rows)
        c["fail_" + f] = sum(rows[i].nz for i in bucket)
    for field in (
        "any_test_failure",
        "failed_action",
        "exit",
        "adverse_tail",
        "exact",
        "loose",
        "unpaired",
        "traced_test",
    ):
        c["has_" + field] = int(bool(c[field]))
    return c


def overall(x, rows):
    c = Counter(
        attempts=1,
        calls=x.usage.get("calls", 0),
        slots=len(rows),
        structural=not rows,
        known_good=x.status == "ok",
        pass_ok=x.status == "ok" and x.score == 1,
    )
    if not rows:
        return c
    mark = x.marks["probable"]
    ledger_counts = ledger(rows, mark)
    assert ledger_counts["calls"] == len(rows)
    del ledger_counts["calls"]
    c.update(ledger_counts)
    missing = [i for i, r in enumerate(rows) if r.noinvoke]
    c.update(
        noinvoke=len(missing),
        any_noinvoke=bool(missing),
        consecutive=sum(i > 0 and rows[i - 1].noinvoke for i in missing),
        at_least_ten=len(missing) >= 10,
        at_least_ten_mass=len(missing) if len(missing) >= 10 else 0,
    )
    for q in rows[:-1]:
        c.update(
            nz=q.nz,
            success=q.success,
            errors=not q.success,
            tool_none=q.family == "uninvoked",
            seen=q.test,
            seen_bad=q.test and q.nz,
            red=q.red,
            green=q.green,
            conflict=q.red and q.green,
            all_hidden=q.hidden,
            all_filtered=q.hidden and q.piped,
            all_exclusive=q.hidden and not q.green,
            all_mixed=q.hidden and q.green,
            host_ok=q.test and q.success,
            filter_cmd=q.test and q.piped,
            filter_bad=q.test and q.nz and q.piped,
        )
    return c


def pair(triple, tables, config):
    idx, kw = config
    stats = compare(triple, idx=idx, **kw)
    if not stats["pairs"]:
        return None
    ia, ib = sorted(idx, key=lambda j: triple[j].marks["probable"])
    xa, xb = triple[ia], triple[ib]
    a, b = tables[ia], tables[ib]
    m, n = xa.marks["probable"], xb.marks["probable"]
    assert m <= n and len(a) == stats["a_calls"] and len(b) == stats["b_calls"]
    u, v = ledger(a, m), ledger(b, n)
    d = Counter(pairs=1, a_pass=xa.score, b_pass=xb.score)
    for key, z in (("a_", u), ("b_", v)):
        d.update({key + k: w for k, w in z.items()})
    ga, gb = len(a) - m, len(b) - n
    rest = ga - gb
    gap = n - m
    d.update(
        increase=max(rest, 0),
        decrease=max(-rest, 0),
        same=not rest,
        positive=rest > 0,
        negative=rest < 0,
        before=gap,
        total=len(a) - len(b),
        after=rest,
        common=min(gap, ga),
        short=ga < gap,
        aligned=max(len(a) - n, 0) - (len(b) - n),
    )
    assert d["after"] == d["total"] + gap == d["common"] + d["aligned"]
    for f in FAMILIES:
        d["delta_" + f] = u["family_" + f] - v["family_" + f]
    assert sum(d["delta_" + f] for f in FAMILIES) == rest
    for key in (
        "hidden",
        "exit",
        "traced_test",
        "failed_action",
        "any_test_failure",
        "bad",
        "exact",
        "unpaired",
        "adverse_tail",
        "test_tail",
    ):
        if not u[key] and not v[key]:
            d["without_" + key] += 1
            d["without_" + key + "_gap"] += rest
    if xa.score == xb.score == 1:
        d.update(both_ok=1, both_ok_gap=rest)
    if not xa.score and not xb.score:
        d.update(both_bad=1, both_bad_gap=rest)

    def path(rows):
        return next((i for i, q in enumerate(rows) if q.match), None)

    aa, bb = path(a), path(b)
    if aa is not None and bb is not None:
        d.update(
            paths=1,
            original=rest,
            lag_a=aa - m,
            lag_b=bb - n,
            lag=(aa - m) - (bb - n),
            retimed=(len(a) - aa) - (len(b) - bb),
            reversed=aa > bb,
            path_tie=aa == bb,
            first_a=m == aa,
            first_b=n == bb,
            first_both=m == aa and n == bb,
        )
        if m == aa and n == bb:
            d.update(first_both_gap=rest)
        assert d["lag"] + d["retimed"] == rest
    return xa.project, d


def dispersion(pairs, reps=4096):
    grouped = defaultdict(Counter)
    for key, z in pairs:
        grouped[key].update(z)
    keys = [
        "after",
        "total",
        "before",
        "delta_look",
        "delta_write",
        "delta_check",
        "delta_uninvoked",
        "delta_other",
        "without_traced_test_gap",
        "without_failed_action_gap",
        "original",
        "lag",
        "retimed",
    ]
    rng = random.Random(860123)
    rows = [tuple(d[k] for k in keys) for d in grouped.values()]
    out = {}
    cols = [[] for _ in keys]
    for _ in range(reps):
        take = [rng.choice(rows) for _ in rows]
        for col, x in zip(cols, map(sum, zip(*take))):
            col.append(x)
    for j, k in enumerate(keys):
        vs = sorted(cols[j])
        ds = [x[j] for x in rows]
        out[k] = dict(
            omit=[sum(ds) - max(ds), sum(ds) - min(ds)],
            resampled=[
                vs[math.ceil(0.025 * reps) - 1],
                vs[math.ceil(0.975 * reps) - 1],
            ],
        )
    return out


def reduce(pairs):
    d = Counter()
    for g, q in pairs:
        d.update(q)
    d["projects"] = len({g for g, q in pairs})
    diffs = sorted((q["after"] for g, q in pairs), reverse=True)
    d.update(
        largest=diffs[0],
        smallest=diffs[-1],
        five_largest=sum(diffs[:5]),
        five_smallest=sum(diffs[-5:]),
    )
    return d


def run(folder, fold):
    rows = defaultdict(lambda: defaultdict(list))
    stats = defaultdict(Counter)
    for panel in dataset(folder, fold):
        trials = process(panel)
        if not trials:
            continue
        for arm in ("opus", "sol"):
            ats = []
            tables = []
            for i in range(3):
                row, t = panel[arm, i], trials[arm, i]
                a = attempt(t, row)
                slots = unpack(row, t)
                stats[arm].update(overall(a, slots))
                ats.append(a)
                tables.append(slots)
            for name, config in NAMES.items():
                result = pair(ats, tables, config)
                if result:
                    rows[arm][name].append(result)
    ref = json.loads((PRIOR / "outcomes" / "paired.json").read_bytes())[fold]
    ans = {}
    for arm, groups in rows.items():
        sums = {k: reduce(pairs) for k, pairs in groups.items()}
        for name, c in sums.items():
            v = ref[arm][name]["counts"]
            for k in ("pairs", "a_calls", "b_calls", "a_pass", "b_pass", "projects"):
                assert c[k] == v[k]
            assert (
                c["before"] == v["pre_gap"] and c["after"] == v["a_rest"] - v["b_rest"]
            )
        ans[arm] = dict(
            scope=stats[arm], panels=sums, stability=dispersion(groups["primary"])
        )
    return ans


if __name__ == "__main__":
    guard()
    a = argparse.ArgumentParser()
    a.add_argument("directory", type=Path)
    a.add_argument("fold", choices=("dev", "test"))
    arg = a.parse_args()
    print(json.dumps(run(arg.directory, arg.fold), indent=1, sort_keys=True))
