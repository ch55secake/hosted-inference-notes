"""Read the selected published scoreboard rows as text, and pin Opus JSON."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen

from source import (
    EFFORTS,
    HERE,
    TASKS,
    materialize,
    require,
    trace_name,
    validate_cases,
)

OPUS = "claude-opus-5-5"
OPUS_PINS = json.loads((HERE / "opus-pins.json").read_bytes())
SCORE_URL = "https://testsuitebench.com/static/data/model-data.js?v=3"
SCORE_PIN = "69263de2ae000e8ad8c0102bbb08da64e426eeadc609f7f5724de2908d31bae9"
FIELDS = [
    "instance_id",
    "testgen_mutation_score_pct",
    "testgen_validity_pct",
    "testgen_cost_usd",
    "testgen_generation_minutes",
    "codegen_score_pct",
    "testgen_tests",
]


def fetch(url, limit):
    with urlopen(
        Request(url, headers={"User-Agent": "TestSuiteBench-paired-research/1.0"}), timeout=45
    ) as response:
        return response.read(limit)


def published(root, online=False):
    """Keep only model-keyed literal JSON fragments. No script evaluation."""
    path = root / "published.txt"
    if online and not path.exists():
        raw = fetch(SCORE_URL, 2_000_000)
        fields = next(row.strip() for row in raw.splitlines() if row.strip().startswith(b"fields:"))
        require(
            json.loads(fields.removeprefix(b"fields:").rstrip(b",")) == FIELDS,
            "changed score schema",
        )
        lines = [
            s.strip().rstrip(b",")
            for s in raw.splitlines()
            if re.match(
                rb'^\s*"(?:claude-opus-5-5_(?:low|medium|high)|gpt-6\.3-astra_(?:low|medium|high|xhigh))":',
                s,
            )
        ]
        data = b"\n".join(lines) + b"\n"
        require(sha256(data).hexdigest() == SCORE_PIN, "changed publisher rows")
        root.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    data = path.read_bytes()
    require(sha256(data).hexdigest() == SCORE_PIN, "changed publisher rows")
    return data


def index(root, effort, online=False):
    pin = OPUS_PINS[effort]
    repo = pin["dataset"]
    rev = pin["revision"]
    require(
        repo == "Kazuki1450/pb-traj-opus_5_5_" + effort and re.fullmatch("[0-9a-f]{40}", rev),
        "bad dataset pin",
    )
    path = root / effort / "index.json"
    remote = online and not path.exists()
    raw = (
        fetch(f"https://huggingface.co/api/datasets/{repo}/revision/{rev}?blobs=true", 5_000_000)
        if remote
        else path.read_bytes()
    )
    obj = json.loads(raw)
    require(
        obj["id"] == repo
        and obj["sha"] == rev
        and not (obj["gated"] or obj["private"] or obj["disabled"]),
        "source unavailable",
    )
    files = {
        s["rfilename"]: {
            "size": s["size"],
            "git_blob": s["blobId"],
            "lfs": s.get("lfs", {}).get("sha256"),
        }
        for s in obj["siblings"]
        if s["rfilename"].endswith("traj.json")
    }
    digest = sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    require(digest == pin["tree_digest"], "wrong trajectory index")
    cases = sorted({name.split("/")[1] for name in files})
    validate_cases(cases)
    require(set(files) == {trace_name(t, k) for k in cases for t in TASKS}, "wrong trajectory set")
    if remote:
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(raw)
    return cases, {
        name: {"size": spec["size"], "git_blob": spec["git_blob"], "sha256": spec["lfs"]}
        for name, spec in files.items()
    }


def acquire_opus(root, online, stages, workers):
    require(1 <= workers <= 4, "use one to four download workers")
    published(root, online)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for effort in EFFORTS[:3]:
            pin = OPUS_PINS[effort]
            cases, files = index(root, effort, online)

            def ensure(name, pin=pin, files=files, folder=root / effort):
                materialize(folder, pin["dataset"], pin["revision"], name, files[name], online)

            for task in stages:
                list(pool.map(ensure, [trace_name(task, k) for k in cases]))
                print(effort, task, len(cases), "Opus JSON verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--scope", choices=("metadata", "codegen", "testgen", "all"), default="all")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    stages = TASKS if args.scope == "all" else (() if args.scope == "metadata" else (args.scope,))
    acquire_opus(args.root, args.fetch, stages, args.workers)
