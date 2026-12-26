"""One-file reconstruction and report generation. No network or model calls."""
import argparse
import importlib
import json
from pathlib import Path
import re
from shutil import copyfile
from zipfile import ZipFile

import shared
from shared import ROOT, PRIOR, cases, work, packet, get, save
import locator

REPEAT = {key: {**value, "issue_text": json.loads((PRIOR / "issues.json").read_text())[key]}
          for key, value in cases.CASES.items()}
NEW = {k: v for suffix in "abc" for k,v in get(f"cases_{suffix}.json").items()}
ALL = {**REPEAT, **NEW}
ARMS = ("plain", "names", "paths")
SEED = "declared-locations-2026-12-26"


def order():
    """Cyclic balanced position assignments. Mix populations within launch blocks."""
    out = [[] for _ in range(3)]
    for pool, keys, arms in (("transfer", NEW, ARMS), ("repeat", REPEAT, ("plain", "paths"))):
        ranks = sorted(keys, key=lambda k: work.digest(SEED+"rank"+k))
        for j, key in enumerate(ranks):
            for period in range(len(arms)):
                arm = arms[(j+period) % len(arms)]
                code = work.digest(f"{SEED}/{period}/{key}")[:6]
                out[period].append(dict(id=code, task=key, arm=arm, block=period+1, panel=pool))
    plan = [r for block in out for r in sorted(block, key=lambda r: work.digest(r["id"]+SEED))]
    assert len({r["id"] for r in plan}) == len(plan)
    return plan


def src(key, good=False):
    if key in REPEAT:
        return cases.source(key, good)
    case = NEW[key]
    with ZipFile(ROOT / "modules.zip") as z:
        data = z.read(case["file"])
    assert work.digest(data.decode()) == get("modules.json")[case["file"]]
    assert case["mode"] in ("forward", "reverse")
    if good != (case["mode"] == "forward"):
        return data.decode()
    lines = data.decode().splitlines()
    boundary = len(lines)
    for n, before, after in reversed(case["changes"]):
        lo = n - 1
        assert 0 <= lo and lo + len(before) <= boundary
        assert lines[lo:lo+len(before)] == before, (key, n)
        lines[lo:lo+len(before)] = after
        boundary = lo
    return "\n".join(lines) + "\n"


def observe(key, source, index, collect=None):
    if key in REPEAT:
        return cases.observe(key, source, index, collect)
    code = importlib.import_module("cases_" + key[0])
    mod = cases.load(source)
    try:
        fn = code.example(key, mod, index)
        if collect is not None:
            with collect:
                out = fn()
        else:
            out = fn()
    except (Exception, SystemExit) as exc:
        tb = exc.__traceback__
        frames = []
        while tb:
            if tb.tb_frame.f_code.co_filename == cases.FILENAME:
                frames.append(tb.tb_lineno)
            tb = tb.tb_next
        return f"{type(exc).__name__}: {exc}", frames
    return repr(out), []


def inputs(key):
    meta = ALL[key]
    text = src(key)
    base = src(key, True)
    bad = packet.PathRecorder(cases.FILENAME)
    good = packet.PathRecorder(cases.FILENAME)
    got, frames = observe(key, text, 0, bad)
    expect, _ = observe(key, base, 0)
    assert got != expect and not re.search(r" at 0x[0-9a-fA-F]{7,}", got+expect), key
    assert observe(key, text, 1, good)[0] == observe(key, base, 1)[0], key
    assert bad.lines and good.lines and not bad.overflow and not good.overflow, key
    issue = meta["issue_text"]
    query = issue + "\n" + got + "\n" + expect
    common = f"Project module: {meta['file']} ({len(text.splitlines())} lines), CPython 3.15.\n"
    common += issue + f"\nObserved: {got}\nExpected: {expect}\n"
    if frames:
        common += "Exception frames in this module, in call order:\n"
        common += "".join(packet.numbered(n, text.splitlines()[n-1]) for n in frames)
    return text, {"plain": common,
                  "names": common + locator.locate(text, query, frames),
                  "paths": common + locator.locate(text, query, frames, bad, good)}


def build(dest=None):
    banner = (PRIOR / "instructions.txt").read_text().replace(".frontier/jobs/", ".frontier/locs/")
    plan = order()
    cache = {}
    for row in plan:
        key, arm, ident = row["task"], row["arm"], row["id"]
        if key not in cache:
            cache[key] = inputs(key)
        text, all_arms = cache[key]
        prompt = banner.replace("IDENT", ident) + "\n" + all_arms[arm]
        row.update(source_sha256=work.digest(text),prompt_sha256=work.digest(prompt),
                   prompt_bytes=len(prompt.encode()),
                   added_bytes=len(all_arms[arm].encode())-len(all_arms["plain"].encode()))
        if dest is not None:
            folder = dest / ident
            folder.mkdir(parents=True, exist_ok=False)
            copyfile(PRIOR / "work.py", folder/"work.py")
            (folder/"task.txt").write_text(text)
            (folder/"issue.txt").write_text(prompt)
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", type=Path)
    a = parser.parse_args()
    plan = build(a.init)
    if a.init:
        save("schedule.json", plan)
    else:
        assert plan == get("schedule.json")
    print(len(plan), "reports verified")
