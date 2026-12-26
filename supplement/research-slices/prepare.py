"""Build deterministic trial inputs. Does not call a model."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

import cases
import packet
from work import digest

HERE = Path(__file__).resolve().parent
ARMS = ("plain", "search", "path")
SEED = "failing-reproduction-18-v1"
NOTES = json.loads((HERE / "issues.json").read_text())


def order():
    # Each block covers all tasks once. Each task sees all three arms.
    # Six tasks per arm in each block, six in each initial position.
    tasks = sorted(cases.CASES, key=lambda k: digest(SEED + k))
    arms = [tuple(ARMS[(j+r) % 3] for r in range(3)) for j in range(3)]
    arms.extend([tuple(reversed(row)) for row in arms[:]])
    result = []
    for b in range(3):
        group = [(key, arms[i % 6][b]) for i, key in enumerate(tasks)]
        for key, arm in sorted(group, key=lambda t: digest(SEED + str(b) + t[0])):
            ident = digest(f"{SEED}-{b}-{key}")[:6]
            result.append(dict(id=ident, task=key, arm=arm, block=b+1))
    assert len({t["id"] for t in result}) == len(result)
    return result


def inputs(key):
    src = cases.source(key)
    fixed = cases.source(key, True)
    bad = packet.PathRecorder(cases.FILENAME)
    good = packet.PathRecorder(cases.FILENAME)
    got, stack = cases.observe(key, src, 0, bad)
    want, _ = cases.observe(key, fixed, 0)
    assert want != got
    assert cases.observe(key, src, 1, good)[0] == cases.observe(key, fixed, 1)[0]
    assert bad.lines and good.lines and not (bad.overflow or good.overflow)
    base = f"Project module: {cases.CASES[key]['file']} ({len(src.splitlines())} lines), CPython 3.15.\n"
    base += NOTES[key] + f"\nObserved: {got}\nExpected: {want}\n"
    lines = src.splitlines()
    if stack:
        base += "Exception frames in this module, in call order:\n"
        base += "".join(packet.numbered(n, lines[n-1]) for n in stack)
    # Both selectors get the same public query. No answer or hidden tests.
    query = NOTES[key] + "\n" + got + "\n" + want
    def add(*traces):
        return base + "\nSelected source lines:\n" + packet.packet(src, query, stack, *traces)
    return src, dict(plain=base, search=add(), path=add(bad, good))


def banner(ident):
    return (HERE / "instructions.txt").read_text().replace("IDENT", ident) + "\n"


def make(dest=None):
    cache = {}
    plan = order()
    for row in plan:
        key, arm, ident = row["task"], row["arm"], row["id"]
        if key not in cache:
            cache[key] = inputs(key)
        src, prompts = cache[key]
        data = banner(ident) + prompts[arm]
        row.update(source_sha256=digest(src), prompt_sha256=digest(data),
                   prompt_bytes=len(data.encode()),
                   added_bytes=len(prompts[arm].encode()) - len(prompts["plain"].encode()))
        if dest is not None:
            folder = dest / ident
            folder.mkdir(parents=True, exist_ok=False)
            copyfile(HERE / "work.py", folder / "work.py")
            (folder / "task.txt").write_text(src)
            (folder / "issue.txt").write_text(data)
    return plan


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs", type=Path)
    cli.add_argument("--schedule", type=Path)
    args = cli.parse_args()
    plan = make(args.jobs)
    if args.schedule:
        args.schedule.write_text(json.dumps(plan, sort_keys=True, indent=2) + "\n")
    else:
        assert plan == json.loads((HERE / "schedule.json").read_text())
    print(f"{len(plan)} planned tasks. Inputs verified.")
