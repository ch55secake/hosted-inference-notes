"""Read two pinned data objects as inert data. No network, rendering or evaluation."""

import json
import sys
from collections import defaultdict
from hashlib import sha256

REVISION = "dfd6075c56b7841b9c254cc70a57e39c1df0076c"
RECORDS = {
    "opus": (
        "swelike__claude-opus-5.5-high.parquet",
        36213846,
        "45b9323ae1b33c7301e60a266594202e6f6684de4386c9d50356783b113bea91",
    ),
    "sol": (
        "swelike__gpt-6.1-sol-high.parquet",
        49548306,
        "52441cc627aa6688150be052044549b0fe6b2e1215f676a254602919f4bc2fff",
    ),
}
FIELDS = [
    "instance_id",
    "repo",
    "run_index",
    "scaffold",
    "model",
    "trajectory_id",
    "trajectory",
    "model_patch",
    "resolved",
    "initial_statement_matches_release",
    "raw_trajectory_sha256",
    "candidate_patch_sha256",
]


def partition(repo):
    return (
        "dev" if sha256(("edit-window/" + repo).encode()).digest()[0] < 85 else "test"
    )


def guard():
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise RuntimeError("Use python -IB with assertions enabled")
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def dataset(base, fold):
    guard()
    import pyarrow as pa
    from pyarrow.parquet import ParquetFile

    pa.set_cpu_count(1)
    assert fold in ("dev", "test")
    pairs = defaultdict(dict)
    names = set()
    for arm, (name, size, digest) in RECORDS.items():
        f = base / name
        assert f.is_file() and not f.is_symlink() and f.stat().st_size == size
        raw = f.read_bytes()
        assert len(raw) == size and sha256(raw).hexdigest() == digest
        p = ParquetFile(pa.BufferReader(raw))
        assert p.metadata.num_rows == 606
        ids = set()
        for batch in p.iter_batches(batch_size=12, columns=FIELDS, use_threads=False):
            for row in batch.to_pylist():
                assert row["scaffold"] == "swelike" and row["run_index"] in range(3)
                assert row["trajectory_id"] not in names
                names.add(row["trajectory_id"])
                t = row["instance_id"]
                ids.add(t)
                if partition(row["repo"]) != fold:
                    continue
                key = arm, row["run_index"]
                assert key not in pairs[t]
                pairs[t][key] = row
        assert len(ids) == 202
    assert len(names) == 1212
    for tid, panel in sorted(pairs.items()):
        assert len(panel) == 6 and len(set(row["repo"] for row in panel.values())) == 1
        yield panel


def parse(row):
    t = json.loads(row["trajectory"])
    assert (
        t["trajectory_id"] == row["trajectory_id"]
        and t["instance_id"] == row["instance_id"]
    )
    assert t["evaluation"]["resolved"] == row["resolved"]
    assert t["provenance"]["raw_trajectory_sha256"] == row["raw_trajectory_sha256"]
    return t
