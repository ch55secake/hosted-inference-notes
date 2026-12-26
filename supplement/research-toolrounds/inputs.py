# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Fetch checksummed passive data, and select one OpenHands trajectory per issue."""

import argparse
import hashlib
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb

HF = "https://huggingface.co/datasets/"
OPENHANDS = (
    HF
    + "nebius/SWE-rebench-openhands-trajectories/resolve/35455389ab51bf5e2306bfd436ef72d0f98bf882/"
)
TASKS = HF + "nebius/SWE-rebench/resolve/89cdfbab4ab1bd8f5a658bb212d1b63624f4f881/data/"
SMITH = (
    HF
    + "SWE-bench/SWE-smith-trajectories/resolve/08e109b4a59eaeebf80e4675cd125d42e7ac99a4/data/"
)
RECENT = (
    HF + "P0u4a/Open-SWE-Traces/resolve/b2a38bbb486d2b42d0867bca0b217ae00e058799/data/"
)
QWEN = "https://huggingface.co/Qwen/Qwen3-Coder-480B-A35B-Instruct/resolve/9d90cf8fca1bf7b7acca42d3fc9ae694a2194069/"
SDK = "https://raw.githubusercontent.com/OpenHands/software-agent-sdk/72acd635ccd02dbec55b1f03aedc106754f13646/"


def files():
    yield (
        "files",
        "sdk_constants.txt",
        SDK + "openhands-tools/openhands/tools/file_editor/utils/constants.py",
        "a5b3f2bfd5bde9d792be138735c8fad8bf6461219135ce98c06f7e20c7507f33",
    )
    for name, root, digest in (
        (
            "trajectories.parquet",
            OPENHANDS,
            "14048dd1fcd22ce094b6e85f8a38f223a9ef1327031aaaad052804870212efa1",
        ),
        (
            "tools.json",
            OPENHANDS,
            "d13c473da05d5cd18f6d2fb23146015585f4159fb64cb819fdc9dd8948caae9d",
        ),
        (
            "config.toml",
            OPENHANDS,
            "d77ab00872c0929474c71ae989fe7cf4046706a7fccf19392e4ddb6953322191",
        ),
        (
            "tokenizer.json",
            QWEN,
            "19564a48c4f71a2a1b937cce34c737a1e662b171c5f5d7edf641a15cd896f07d",
        ),
        (
            "tokenizer_config.json",
            QWEN,
            "60f6e8cb15c98dd07300a3cc465ea662de245d2095e4245616af21b2324db3fc",
        ),
        (
            "test-00000-of-00002.parquet",
            TASKS,
            "39d4791f12cf5ee2a2e56d47eeef559642a800534ff053e1ae3acab0a0c87067",
        ),
        (
            "test-00001-of-00002.parquet",
            TASKS,
            "c50af8bffbfe70fc3a89b2e47825f299bc04c1058318fe2263b7e4857f8193d7",
        ),
    ):
        yield ("main" if root != TASKS else "files", name, root + name, digest)
    for i, digest in enumerate(
        (
            "b2ed3306388214a938193f22bcc945dfed299f5c61009a6c7594a1af38ebf081",
            "abf72854ab2a0888247a31849c1b675d91a62ed09b80c3dd8e355622fdf9bfa1",
            "cffb5eb4ff84a9674fef2e625fea5b55bdb8d4e83f5ccc3fc43d0b664410047d",
            "c1dcee885ae25b31a842df1e85c2fb02a3599c5ec990a3378f7796dbf223bb7b",
            "4311a9a790b941453a0a32002b1ad800046474902f357a4efb1a306186213ed1",
            "c96df2b712f864e706e54cff3563514237a7f736e96e2dd668f0023bf3e98ab8",
            "a4ad14f62d59933e193f7d81a34915a2a0d674fbfc0544eb531c7626038c2181",
            "608c84a92487b648fa528219488cd32fe02d33563f68f29f863b43efa5d8fc4d",
        )
    ):
        name = f"train-{i:05d}-of-00008.parquet"
        yield ("smith", name, SMITH + name, digest)
    for agent, shards, digest in (
        (
            "openhands",
            6,
            "5144311d73969e9620948c0fd2065cede5bc268feb06bb48344bb31008face4f",
        ),
        (
            "sweagent",
            8,
            "5bc6b9b451f7abb06fd1ad4bc9242a511bdfa565d1a459255bd4404b4ca281dc",
        ),
    ):
        url = (
            RECENT
            + f"{agent}/qwen38_flash_next/swe-rebench-v2/thinking-medium/train-00000-of-{shards:05d}.parquet"
        )
        yield ("recent", f"{agent}.parquet", url, digest)


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(root, record):
    _, name, url, digest = record
    path = root / name
    if path.exists():
        if checksum(path) != digest:
            raise ValueError(
                f"Unrecognized local file: {path}. Select another data directory."
            )
        return
    for i in range(4):
        tmp = path.with_suffix(".part")
        try:
            with urllib.request.urlopen(url, timeout=120) as inp, tmp.open("wb") as out:
                while chunk := inp.read(2**20):
                    out.write(chunk)
            if checksum(tmp) != digest:
                raise ValueError(f"checksum mismatch for {name}")
            tmp.replace(path)
            return
        except (urllib.error.URLError, TimeoutError, ValueError):
            tmp.unlink(missing_ok=True)
            if i == 3:
                raise
            time.sleep(2**i)


def connection():
    return duckdb.connect(config={"threads": 2, "memory_limit": "2GB"})


def select(root):
    path = str(root / "trajectories.parquet")
    with connection() as db:
        totals = db.execute(
            """
          select count(*), count(distinct trajectory_id), count(distinct repo),
                 count(distinct instance_id), count(distinct hash(tools))
          from read_parquet(?)
        """,
            [path],
        ).fetchone()
        assert totals == (67074, 67074, 1823, 6306, 1), totals
        db.execute(
            """
            create temporary table picks as
            select repo, instance_id, min_by(trajectory_id,sha256(trajectory_id)) as tid,
                   left(sha256(lower(repo)), 1) in ('0','1','2') as dev
            from read_parquet(?) group by repo, instance_id
        """,
            [path],
        )
        for split, expected in (("dev", (1605, 350)), ("test", (4701, 1473))):
            condition = split == "dev"
            out = str(root / f"{split}.parquet")
            db.execute(
                """
                copy (
                    select trajectory_id, t.repo, t.instance_id, trajectory, resolved
                    from read_parquet($1) t join picks p on p.tid=t.trajectory_id
                    where p.dev=$2
                ) to $3 (format parquet, row_group_size 128)
            """,
                [path, condition, out],
            )
            counts = db.execute(
                """
                select count(distinct instance_id), count(distinct repo)
                from read_parquet(?)
            """,
                [out],
            ).fetchone()
            assert counts == expected, counts
            print(split, counts)


def rows(cursor):
    while batch := cursor.fetchmany(64):
        yield from batch


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument(
        "--parts",
        nargs="+",
        choices=("main", "files", "smith", "recent"),
        default=["main", "files", "smith", "recent"],
    )
    args = parser.parse_args()
    args.data_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(
            pool.map(
                lambda x: fetch(args.data_dir, x),
                [record for record in files() if record[0] in args.parts],
            )
        )
    if "main" in args.parts:
        select(args.data_dir)
