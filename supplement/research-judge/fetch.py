"""Fetch or verify the pinned, public Zero2Repo Astra sessions for 50 tasks."""

import argparse
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
REVISION = "df4217feaee3921e169986d3b462efe3d50c58d7"
REPO = "Amorth710/Zero2repo_Trajectory"
MODEL = "gpt-6.3-astra"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/"
TREE = f"https://huggingface.co/api/datasets/{REPO}/tree/{REVISION}/"
SPLIT = "a768d8e76fae2553b4da386d9c3110de8e0aefdaf395ba499206bba6efba5949"


def check(cond, explain):
    if not cond:
        raise ValueError(explain)


def cases():
    raw = (HERE / "cases.txt").read_bytes()
    check(sha256(raw).hexdigest() == SPLIT, "case membership digest")
    keys = raw.decode("ascii").splitlines()
    check(len(keys) == len(set(keys)) == 50, "wrong number of selected cases")
    return keys


def get(url, maxlen):
    for attempt in range(5):
        try:
            req = Request(url, headers={"User-Agent": "Zero2Repo-public-results-research/1.0"})
            with urlopen(req, timeout=60) as r:
                body = r.read(maxlen + 1)
            check(len(body) <= maxlen, "oversize object")
            return body
        except HTTPError as exc:
            if (exc.code < 500 and exc.code != 429) or attempt == 4:
                raise
            time.sleep(60 if exc.code == 429 else 2**attempt)
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2**attempt)


def entries(case):
    check(case in cases(), "case outside panel")
    root = f"runs/{MODEL}/{case}/"
    rows = json.loads(get(TREE + root[:-1] + "?recursive=true", 160_000))
    found = {}
    for obj in rows:
        remote = obj["path"]
        if obj["type"] != "file" or not remote.endswith(".jsonl"):
            continue
        candidate = re.fullmatch(
            re.escape(root) + r"run-([123])/trajectory/session/[A-Za-z0-9_./-]+\.jsonl", remote
        )
        check(candidate and ".." not in remote, "unexpected trajectory path")
        slot = int(candidate[1])
        check(slot not in found, "duplicate slot")
        found[slot] = obj
    check(set(found) == {1, 2, 3}, "missing slot")
    return found


def fetch_case(root, case, pins, online):
    folder = root / "astra" / case
    names = [folder / f"run-{i}.jsonl" for i in (1, 2, 3)]
    source = entries(case) if online and not all(f.exists() for f in names) else None
    results = []
    for i, path in enumerate(names, 1):
        if path.exists():
            raw = path.read_bytes()
        else:
            check(source is not None, "missing cache entry")
            item = source[i]
            check(0 < item["size"] <= 3_000_000, "unexpected length")
            raw = get(BASE + item["path"], item["size"])
            head = b"blob " + str(len(raw)).encode("ascii") + b"\x00"
            check(
                len(raw) == item["size"]
                and sha1(head + raw, usedforsecurity=False).hexdigest() == item["oid"],
                "source blob mismatch",
            )
        data = [len(raw), sha256(raw).hexdigest()]
        if pins is not None:
            check(data == pins[case][i - 1], "session digest mismatch")
        if not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".part")
            temp.write_bytes(raw)
            temp.replace(path)
        results.append(data)
    return results


def load(root, online=False, workers=1):
    check(1 <= workers <= 4, "one to four workers")
    check(
        HERE != root.resolve() and HERE not in root.resolve().parents,
        "put the cache outside this directory",
    )
    keys = cases()
    pins = json.loads((HERE / "sessions.json").read_bytes())
    check(list(pins) == keys, "wrong pin order")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        all_pins = list(pool.map(lambda key: fetch_case(root, key, pins, online), keys))
    print(sum(len(row) for row in all_pins), "sessions verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    load(args.root, args.fetch, args.workers)
