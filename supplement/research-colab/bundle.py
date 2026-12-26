"""Build a small, reproducible input archive without account or grading data.

This script reads two public task extracts, explicit experiment modules and
snapshot manifests. It never contacts a service or creates a runtime.
"""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
HOME = HERE.parent
RANKING = HOME / "research-ranking"
RUNTIME = [
    "run.py",
    "views.py",
    "preflight.json",
    "../research-handles/handles.py",
    "../research-handles/labels.txt",
    "../research-handles/baselines.py",
    "../research-toolrounds/lineview.py",
    "../research-address/model.sha256",
    "../research-address/replication-model.sha256",
]
SUPPORT = [
    "research-address/checkpoint.py",
    "research-address/fetch_model.py",
    "research-address/fetch_replication.py",
    "run_identity.py",
    "research-colab/cuda12.txt",
    "research-colab/cuda13.txt",
    "research-colab/runner.py",
    "research-colab/setup_vm.py",
]
PACKETS = ["handles/tasks.jsonl", "transfer/tasks.jsonl"]


def digest(data):
    return sha256(data).hexdigest()


def checked(manifest, base, root):
    entries = {}
    for line in manifest.read_text().splitlines():
        expected, name = line.split()
        source = base / name
        filename = source.resolve()
        if not filename.is_relative_to(root) or source.is_symlink():
            raise ValueError(name)
        if name in entries or digest(filename.read_bytes()) != expected:
            raise ValueError(f"Unexpected study input {name}")
        entries[name] = expected
    return entries


def subset(sources):
    known = checked(RANKING / "frozen.sha256", RANKING, HOME)
    originals = checked(RANKING / "packets.sha256", sources, sources)
    files = {}
    for name in sorted(RUNTIME):
        source = (RANKING / name).resolve()
        path = source.relative_to(HOME).as_posix()
        content = source.read_bytes()
        assert digest(content) == known[name]
        files[path] = content
    # Verify all originals locally first. Send just the runtime subset with
    # the same checksums as its entries in the locally committed manifest.
    files["research-ranking/frozen.sha256"] = "".join(
        f"{known[name]}  {name}\n" for name in RUNTIME
    ).encode()
    for name in SUPPORT:
        source = HOME / name
        assert not source.is_symlink() and source.is_file()
        files[name] = source.read_bytes()
    keys = set()
    for name, count in zip(PACKETS, (144, 57), strict=True):
        raw = (sources / name).read_bytes()
        assert digest(raw) == originals[name]
        tasks = list(map(json.loads, raw.splitlines()))
        assert len(tasks) == count
        for task in tasks:
            assert set(task) == {"source", "path", "question", "key"}
            assert all(type(x) is str for x in task.values())
            assert task["key"] not in keys
            keys.add(task["key"])
        files[f"inputs/{name}"] = raw
    pf = json.loads(files["research-ranking/preflight.json"])
    assert set(pf) == {"tokens", "cases"}
    assert len(keys) == len(pf["cases"]) == 201
    assert keys == {m["key"] for m in pf["cases"]}
    assert all(
        set(m) == {"key", "cohort", "full", "tags", "best", "arms", "short"}
        for m in pf["cases"]
    )
    return files


def bundle(sources, out):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    files = subset(sources.resolve())
    fingerprints = {k: digest(v) for k, v in files.items()}
    files["input.json"] = json.dumps(fingerprints, indent=2, sort_keys=True).encode()
    with ZipFile(out, "x") as z:
        for key, value in sorted(files.items()):
            info = ZipInfo(key, (2026, 12, 26, 0, 0, 0))
            info.external_attr = 0o600 << 16
            z.writestr(info, value, compress_type=ZIP_DEFLATED, compresslevel=6)
    with ZipFile(out) as z:
        assert sorted(z.namelist()) == sorted(files)
        assert all(z.read(path) == data for path, data in files.items())
    return {
        "archive": digest(out.read_bytes()),
        "files": len(files),
        "bytes": out.stat().st_size,
        "index": digest(files["input.json"]),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sources", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    print(json.dumps(bundle(a.sources, a.out), sort_keys=True))
