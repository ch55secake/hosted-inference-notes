"""Verify the frontier preprints from bundled evidence only, without downloads."""
import argparse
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
}
INTERNAL_TESTS = {"frontier", "poll"}
CHECK_PAPER = {"frontier", "poll", "parallel", "sleep", "slices", "inline", "map", "components", "packages"}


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
    print(f"Verified {len(chosen)} frontier studies against local evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("papers", type=int, nargs="*", help="paper numbers, default all")
    parser.add_argument("--verbose", action="store_true")
    opt = parser.parse_args()
    verify(opt.papers, opt.verbose)
