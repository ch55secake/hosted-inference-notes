"""Verify the frontier preprints from bundled evidence only, without downloads."""
import argparse
from collections import Counter
import csv
import json
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STUDIES = {
    30: ("claude-bench", "transfer", "frontier"),
    31: ("poll",),
    32: ("claude-sources",),
    33: ("parallel",),
    34: ("judge",),
    35: ("sleep",),
    36: ("usage",),
    37: ("slices",),
    38: ("inline",),
    39: ("expansion",),
    40: ("early",),
    41: ("map",),
    42: ("components",),
    43: ("packages",),
    44: ("instructions",),
}
INTERNAL_TESTS = {"frontier", "poll"}
CHECK_PAPER = {"frontier", "poll", "parallel", "sleep", "slices", "inline", "map", "components", "packages", "instructions"}


def source(n):
    matches = sorted((ROOT / "preprints").glob(f"{n}-*.tex"))
    if len(matches) != 1:
        raise ValueError(f"Expected one LaTeX file for paper {n}, found {matches}")
    return matches[0]


def run(folder, *args):
    command = [sys.executable, "-E", "-s", "-S", "-B", *map(str, args)]
    proc = subprocess.run(command, cwd=folder, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
    if proc.returncode:
        sys.stderr.write(proc.stdout)
        raise SystemExit(f"Verification failed in {folder.name} running {command[5:]}")
    for line in proc.stdout.splitlines():
        if re.match(r"^Ran [0-9]+ tests? ", line):
            print("   ", line)
    return proc.stdout


def verify_manifests(folder):
    for filename in ("SHA256SUMS", "frozen.sha256"):
        path = folder / filename
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            digest, name = line.split(maxsplit=1)
            name = name.removeprefix("*")
            target = (folder / name).resolve()
            if not target.is_relative_to(ROOT):
                raise ValueError(f"invalid manifest path in {path}")
            if sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Digest mismatch in {folder.name}/{name}")


def coverage():
    """Reconcile study reuse and check the totals against the portable guide."""
    def path(name):
        return HERE / ("research-" + name)

    def load(name):
        return json.loads(path(name).read_bytes())

    def lines(name):
        return [json.loads(line) for line in path(name).read_bytes().splitlines()]

    bench = lines("claude-bench/dev.jsonl") + lines("claude-bench/test.jsonl")
    assert len(bench) == len({r["id"] for r in bench}) == 765
    assert {r["model_name"] for r in bench} == {
        "claude-sonnet-5-6", "claude-opus-5-6", "gpt-6.3-astra"}
    totals = Counter(r["model_provider"] for r in bench)
    assert totals == {"anthropic": 510, "openai": 255}

    # The two transfer analyses share their Sonnet sample.
    cost = load("transfer/summary.json")
    timing = load("transfer/timing.json")
    assert cost["case_count"] == timing["case_count"] == 50
    s, t = cost["reward"]["S"]["raw_sums"], timing["reward"]["S"]["raw_sums"]
    assert all(s[k] == t[k] for k in ("attempts", "wins", "output_tokens", "time_cs"))
    a = timing["reward"]["A"]["raw_sums"]["attempts"]
    assert cost["records"] == s["attempts"] * 2 == 300
    assert timing["slots"] == s["attempts"] + a == 300
    totals.update(anthropic=cost["records"], openai=a)

    project = Counter()
    for key, entry in load("claude-sources/audit.json").items():
        if "records" in entry:
            project[key.split("/")[1]] += entry["records"]
    assert project == {"claude-opus-5-5": 990, "gpt-6.3-astra": 1320}
    totals.update(anthropic=project["claude-opus-5-5"], openai=project["gpt-6.3-astra"])

    # Paper 39 distributes aggregates. Reconstruct its matched cell counts.
    # In the single-round Opus file one task was missing its partner.
    panels = load("expansion/audit.json")
    pairs = {name.removesuffix(".ndjson"): obj["pairs"] for name, obj in panels.items()}
    assert pairs == {"swe-builder": 75, "swe-concise": 80, "swe-opus": 74, "swe-streams": 150}
    baseline = 2 * sum(pairs.values())
    early_labels = {"screen": "screen-django", "django": "final-django", "small": "final-small"}
    with path("early/observations.csv").open() as f:
        early = {(early_labels[r["source"]], int(r["task_index"])-1, int(r["round"]), r["arm"])
                 for r in csv.DictReader(f)}

    def slots(study):
        rows = lines(study + "/measurements.jsonl")
        keys = {(r["panel"], r["task"], r["round"], r["arm"]) for r in rows}
        assert len(rows) == len(keys)
        return keys

    configs, instructions = slots("components"), slots("instructions")
    shared = {r for r in configs if r[0] in pairs and r[3] in ("stock", "slimskills")}
    assert Counter(r[0] for r in shared) == {"swe-streams": 150, "swe-concise": 160}
    assert all(0 <= task < 75 and 1 <= n <= (10 if panel == "swe-concise" else 2)
               for panel, task, n, arm in shared)
    assert len(early) == 188 and not (configs & early)
    assert not {r[0] for r in early | instructions} & pairs.keys()
    assert len(instructions & early) == 188 and len(instructions & configs) == 32
    added = len(instructions - early - configs)
    assert (baseline, len(configs-shared), added) == (758, 339, 228)
    half = baseline + len((early | configs | instructions) - shared)
    assert half == 1513
    totals.update(anthropic=half)
    assert totals == {"anthropic": 3313, "openai": 1725}

    # Tickets on previously seen issues have different identifiers.
    designs = [load(name + "/schedule.json") for name in ("slices", "map", "packages")]
    records = [r for group in designs for r in group]
    cases = [{(r["task"], r["source_sha256"]) for r in group} for group in designs]
    assert [len(t) for t in designs] == [54, 84, 72]
    assert cases[0] < cases[1] and cases[1].isdisjoint(cases[2])
    tasks = len(set.union(*cases))
    assert len(records) == len({r["id"] for r in records}) == 210 and tasks == 52
    guide = (ROOT / "FRONTIER.md").read_text()
    assert f'| Total archived | {totals["anthropic"]:,} | {totals["openai"]:,} | {sum(totals.values()):,} records |' in guide
    assert f"{len(records)} fresh repair sessions on {tasks} distinct" in guide
    print(f"Coverage verified. {sum(totals.values()):,} archive records including {half:,} HalfToken,"
          f" plus {len(records)} live assignments on {tasks} issues.")


def verify(selection, verbose=False):
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    chosen = list(dict.fromkeys(selection or STUDIES))
    if set(chosen) - STUDIES.keys():
        raise SystemExit(f"Choose from {list(STUDIES)}")
    for n in chosen:
        paper = source(n)
        print(f"[{n}] {paper.stem}", flush=True)
        if not paper.with_suffix(".pdf").is_file():
            raise FileNotFoundError(paper.with_suffix(".pdf"))
        for study in STUDIES[n]:
            folder = HERE / ("research-" + study)
            verify_manifests(folder)
            scripts = []
            tests = sorted(x.stem for x in folder.glob("test_*.py"))
            if tests and study not in INTERNAL_TESTS:
                scripts.append(["-m", "unittest", "-q", *tests])
            if study == "claude-bench":
                scripts.append(["loader.py", "--split", "all"])
            else:
                if study == "early":
                    scripts.append(["analyze.py"])
                extra = ["--paper", paper] if study in CHECK_PAPER else []
                scripts.append(["verify.py", *extra])
            for args in scripts:
                log = run(folder, *args)
                if verbose:
                    print(log.rstrip())
            print(f"    {study} passed", flush=True)
    if set(chosen) == STUDIES.keys():
        coverage()
    print(f"Verified {len(chosen)} frontier studies against local evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("papers", type=int, nargs="*", help="paper numbers, default all")
    parser.add_argument("--verbose", action="store_true")
    opt = parser.parse_args()
    verify(opt.papers, opt.verbose)
