"""Bind an output ledger to a model snapshot, active launch and raw journal.

A manifest records the observed association. It is not remote attestation.
For papers 16 and 17, calling scripts checked and recorded each model path
against the command line while the corresponding run was active.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from hashlib import file_digest, sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "research-address"))

from checkpoint import signature, verify_snapshot

STUDIES = {
    "handles": ("interact.py", "choices", 576),
    "ranking": ("run.py", "ranked", 804),
}
MODELS = {"7": "Qwen2.5-Coder-7B-Instruct-4bit", "4": "Qwen3-4B-Instruct-2507-4bit"}


def digest(file):
    with file.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def lines(path):
    return list(map(json.loads, path.read_bytes().splitlines()))


def checked(study, size, node, path):
    folder = HERE / ("research-" + study)
    script, label, count = STUDIES[study]
    assert node["generator"] == script
    assert node["generator_sha"] == digest(folder / script)
    assert node["model"] == MODELS[size]
    assert node["manifest_sha"] == signature(size)
    assert node["records"] == count
    assert node["ledger"] == f"{label}-{size}.jsonl"
    assert node["ledger_sha"] == digest(folder / node["ledger"])
    assert node["journal"] == f"raw-{size}.jsonl"
    assert 0 < node["active_rows"] < count
    assert datetime.fromisoformat(node["checked"]) <= datetime.fromisoformat(
        node["closed"]
    )
    for field in ("active_prefix_sha", "journal_sha"):
        assert len(node[field]) == 64 and int(node[field], 16) >= 0
    public = lines(folder / node["ledger"])
    assert len(public) == count
    if path is None:
        return
    raw = path / node["journal"]
    assert node["journal_sha"] == digest(raw)
    prefix = raw.read_bytes().splitlines(keepends=True)[: node["active_rows"]]
    assert node["active_prefix_sha"] == sha256(b"".join(prefix)).hexdigest()
    for full, out in zip(lines(raw), public, strict=True):
        for key in ("key", "mode", "prompt_sha", "answer_sha", "input", "output", "ms"):
            assert full[key] == out[key]


def record(study, size, path, model):
    folder = HERE / ("research-" + study)
    script, label, count = STUDIES[study]
    raw = path / f"raw-{size}.jsonl"
    found = verify_snapshot(model, size)
    # Only retain the complete rows of the growing journal.
    data = raw.read_bytes()
    prefix = data[: data.rfind(b"\n") + 1]
    observed = prefix.count(b"\n")
    assert 0 < observed < count
    node = {
        "generator": script,
        "generator_sha": digest(folder / script),
        "model": MODELS[size],
        "manifest_sha": found,
        "journal": raw.name,
        "ledger": f"{label}-{size}.jsonl",
        "records": count,
        "active_rows": observed,
        "active_prefix_sha": sha256(prefix).hexdigest(),
        "checked": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    with (path / f"active-{size}.json").open("x") as stream:
        print(json.dumps(node, indent=2), file=stream)
    print("Snapshot and journal prefix", study, size, observed)


def measured(study):
    """The ranking transfer was omitted under the time allocation."""
    return ("7",) if study == "ranking" else tuple(MODELS)


def close(study, path):
    folder = HERE / ("research-" + study)
    result = {}
    for size in measured(study):
        node = json.loads((path / f"active-{size}.json").read_text())
        node.update(
            journal_sha=digest(path / node["journal"]),
            ledger_sha=digest(folder / node["ledger"]),
            closed=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        checked(study, size, node, path)
        result[size] = node
    with (folder / "runs.json").open("x") as stream:
        print(json.dumps(result, indent=2, sort_keys=True), file=stream)


def check(study, path):
    folder = HERE / ("research-" + study)
    result = json.loads((folder / "runs.json").read_text())
    assert set(result) == set(measured(study))
    for size in measured(study):
        checked(study, size, result[size], path)
    assert len({n["journal_sha"] for n in result.values()}) == len(result)
    print(study, "ledger manifests agree")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=STUDIES)
    parser.add_argument("--journal-dir", type=Path)
    parser.add_argument("--size", choices=MODELS)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--close", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    if args.size or args.snapshot:
        if not args.size or not args.snapshot or not args.journal_dir or args.close:
            parser.error("Supply size, snapshot and journal directory")
        record(args.study, args.size, args.journal_dir, args.snapshot)
    else:
        if args.close:
            if not args.journal_dir:
                parser.error("Supply journal directory")
            close(args.study, args.journal_dir)
        check(args.study, args.journal_dir)
