"""Obtain byte lengths of published input specifications from a pinned tree."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen

from source import require, validate_cases

TREE = "1862cc32a857064d56ec2e1a9d9ebf9f6d1ca797"
PIN = "c9fea348654385416555ff9211f9457f79c10eee50cb73226baa2f00d4ab02fc"


def sizes(raw):
    data = json.loads(raw)
    require(data["sha"] == TREE and data["truncated"] is False, "incomplete spec tree")
    blobs = sorted(
        (i["path"], i["size"], i["sha"])
        for i in data["tree"]
        if i["type"] == "blob" and i["path"].endswith("/spec.md")
    )
    digest = sha256(json.dumps(blobs, separators=(",", ":")).encode()).hexdigest()
    require(digest == PIN, "unexpected specification metadata")
    result = {path.removesuffix("/spec.md"): n for path, n, _ in blobs}
    validate_cases(list(result))
    return result


def read_sizes(root, online=False):
    path = root / "spec.json"
    if not path.exists() and online:
        root.mkdir(exist_ok=True, parents=True)
        url = f"https://api.github.com/repos/eth-sri/testsuitebench/git/trees/{TREE}?recursive=1"
        with urlopen(
            Request(url, headers={"User-Agent": "TestSuiteBench-paired-research/1.0"}), timeout=30
        ) as response:
            raw = response.read(2_000_000)
        sizes(raw)
        path.write_bytes(raw)
    return sizes(path.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    print(len(read_sizes(args.root, args.fetch)), "specification sizes verified")
