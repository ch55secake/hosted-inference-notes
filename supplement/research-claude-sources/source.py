"""Fetch TestSuiteBench data as inert bytes and validate both levels of pins."""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE / "pins.json").read_bytes())
EFFORTS = ("low", "medium", "high", "xhigh")
TASKS = ("codegen", "testgen")
MODEL = "gpt-6.3-astra"
KEY_HASH = "8ccffad1bc24fd5c339518ab1e5c6994cdabba99ce18abbc235ec072a6da77b3"


def require(flag, message):
    if not flag:
        raise ValueError(message)


def owner(case):
    require(
        re.fullmatch(r"[A-Za-z0-9_.-]+__[A-Za-z0-9_.-]+\.[0-9a-f]{7,40}", case), "bad project key"
    )
    return case.split("__", 1)[0].lower()


def development(case):
    h = sha256(b"wp32-effort-owner-v1\0" + owner(case).encode("ascii")).digest()
    return 3 * int.from_bytes(h, "big") < 2**256


def validate_cases(cases):
    require(len(cases) == len(set(cases)) == 165, "wrong project count")
    require(
        sha256(("\n".join(sorted(cases)) + "\n").encode("ascii")).hexdigest() == KEY_HASH,
        "unexpected project set",
    )
    for flag, n, m in [(True, 55, 52), (False, 110, 102)]:
        group = [x for x in cases if development(x) == flag]
        require(len(group) == n and len({owner(x) for x in group}) == m, "unexpected split")


def trace_name(task, case):
    owner(case)
    require(task in TASKS, "unknown task")
    return f"{task}/{case}/" + ("traj.json" if task == "codegen" else f"{case}.traj.json")


def verify(raw, spec):
    require(len(raw) == spec["size"], "wrong file size")
    if spec.get("sha256"):
        require(sha256(raw).hexdigest() == spec["sha256"], "wrong file digest")
    else:
        header = b"blob " + str(len(raw)).encode("ascii") + b"\0"
        require(
            sha1(header + raw, usedforsecurity=False).hexdigest() == spec["git_blob"],
            "wrong git blob",
        )
    return raw


def read_file(folder, relative, spec):
    return verify((folder / relative).read_bytes(), spec)


def parse_manifest(raw, effort):
    obj = json.loads(raw)
    require(obj["model"] == MODEL and obj["reasoning"] == effort, "bad model or effort")
    require(obj["configuration_id"] == f"astra63-{effort}", "unexpected configuration")
    cases = obj["tasks"]
    validate_cases(cases)
    files = obj["files"]
    require(
        set(files) == {trace_name(task, key) for task in TASKS for key in cases},
        "unexpected file set",
    )
    for spec in files.values():
        require(
            0 < spec["size"] <= 12_000_000 and re.fullmatch("[0-9a-f]{64}", spec["sha256"]),
            "bad pin",
        )
    return sorted(cases), files


def get_manifest(folder, effort):
    return parse_manifest(
        read_file(folder, "manifest.json", PINS[effort]["files"]["manifest.json"]), effort
    )


def materialize(folder, dataset, revision, relative, spec, online):
    dest = folder / relative
    if dest.exists() or not online:
        read_file(folder, relative, spec)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/datasets/{dataset}/resolve/{revision}/{relative}"
    request = Request(url, headers={"User-Agent": "TestSuiteBench-paired-research/1.0"})
    for attempt in range(6):
        try:
            with urlopen(request, timeout=90) as response:
                raw = verify(response.read(spec["size"] + 1), spec)
            break
        except urllib.error.HTTPError as exc:
            if attempt == 5 or (exc.code not in (408, 429) and exc.code < 500):
                raise
            time.sleep(
                max(
                    2**attempt,
                    int(exc.headers.get("Retry-After", "60" if exc.code == 429 else "0")),
                )
            )
        except (OSError, TimeoutError):
            if attempt == 5:
                raise
            time.sleep(2**attempt)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(raw)
    tmp.replace(dest)


def acquire(root, online, stages, workers):
    require(1 <= workers <= 4, "use one to four download workers")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for effort in EFFORTS:
            pin = PINS[effort]
            folder = root / effort
            require(
                pin["dataset"] == "Kazuki1450/pb-traj-astra_6_3_" + effort
                and re.fullmatch(r"[a-f0-9]{40}", pin["revision"]),
                "bad dataset pin",
            )

            def ensure(pair, pin=pin, folder=folder):
                name, spec = pair
                materialize(folder, pin["dataset"], pin["revision"], name, spec, online)

            list(pool.map(ensure, pin["files"].items()))
            cases, traces = get_manifest(folder, effort)
            for task in stages:
                names = [trace_name(task, key) for key in cases]
                list(pool.map(ensure, [(name, traces[name]) for name in names]))
                print(effort, task, len(names), "traces verified", flush=True)
            print(effort, "metadata verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "--fetch", action="store_true", help="allow downloading absent pinned files"
    )
    parser.add_argument("--scope", choices=("metadata", "codegen", "testgen", "all"), default="all")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    stages = TASKS if args.scope == "all" else (() if args.scope == "metadata" else (args.scope,))
    acquire(args.root, args.fetch, stages, args.workers)
