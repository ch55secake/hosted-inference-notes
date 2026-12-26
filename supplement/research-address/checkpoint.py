"""Offline input verification for local model studies using the two pinned snapshots."""

from hashlib import file_digest, sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {"7": "model.sha256", "4": "replication-model.sha256"}


def signature(size):
    return sha256((HERE / FILES[size]).read_bytes()).hexdigest()


def verify_snapshot(folder, size):
    root = Path(folder)
    catalog = (HERE / FILES[size]).read_text()
    expected = {}
    for line in catalog.splitlines():
        digest, name = line.split()
        if Path(name).name != name or name in expected:
            raise ValueError("Malformed snapshot manifest")
        expected[name] = digest
    supplied = {
        f.name for f in root.iterdir() if f.is_file() and not f.name.startswith(".")
    }
    if expected.keys() != supplied:
        raise ValueError("Unexpected snapshot contents")
    for name, digest in expected.items():
        with (root / name).open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Unexpected snapshot file " + name)
    return signature(size)


if __name__ == "__main__":
    import sys

    print(verify_snapshot(*sys.argv[1:]))
