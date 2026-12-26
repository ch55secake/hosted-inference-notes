"""Additional visible-only measurements using the existing sealed interpreters."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
SPLICE = HERE.parent / "research-splice"
WORKER = HERE.parent / "research-mechanisms" / "worker.py"
sys.path.insert(0, str(SPLICE))
from deadline import search
from experiment import rows


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def task_packet(task):
    if sys.platform != "darwin" or sys.version_info[:2] != (3, 13) or not __debug__:
        raise RuntimeError("The sealed workers require macOS and Python 3.13")
    if len(task["examples"]) != 4:
        raise ValueError("Expected four visible examples")
    return {k: task[k] for k in ("id", "source", "examples")}


def compact(report):
    return {
        "n": report["n"],
        "sha": report["sha"],
        "examined": report.get("examined"),
        "runs": report.get("runs"),
        "timeouts": report.get("timeouts"),
        "aborted": bool(report.get("aborted")),
        "outer": bool(report.get("worker_timeout")),
        "wall_us": round(1000 * report["wall_ms"]),
    }


def deletion(task, i):
    packet = task_packet(task)
    xs = packet["examples"]
    packet["examples"] = xs[:i] + xs[i + 1 :]
    _, report = search(packet, packet["source"], is_source=True)
    return compact(report)


def behavioral(task):
    """An independent 15 ms search with the 32 unlabelled probes of paper 11.

    The unmodified worker expects a tests field. This pass supplies an empty
    list. Its vacuous test results are discarded. No reserved cases exist here.
    """
    t = task_packet(task)
    pair = {"a": {"code": t["source"], "out": 0, "original": 0}, "b": None, "c": None}
    payload = {
        "id": t["id"],
        "kind": "apps",
        "prompt": "",
        "examples": t["examples"],
        "samples": [pair],
        "tests": [],
    }
    start = perf_counter_ns()
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(WORKER)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=1,
            check=True,
            env={},
        )
        obj = json.loads(result.stdout)
        if obj["id"] != t["id"] or obj["blind_n"]:
            raise ValueError("Unexpected worker packet")
        s = obj["groups"][0]["stats"]
        record = {k: s[k] for k in ("n", "classes", "probes", "splits", "tried")}
        record["timeouts"] = sum(
            v for k, v in obj["counts"].items() if k.endswith("_timeout")
        )
        record["outer"] = False
    except subprocess.TimeoutExpired:
        record = {"outer": True}
    record["wall_us"] = round((perf_counter_ns() - start) / 1000)
    return record


def measure(task, n):
    # Control also uses the independent search whenever more than one spelling passed.
    probe = behavioral(task) if n > 1 else None
    return {
        "id": task["id"],
        "probe": probe,
        "drop": [deletion(task, i) for i in range(4)],
    }


def development(path, output):
    manifest = json.loads((SPLICE / "membership.json").read_text())["test"]
    if digest(path) != manifest["tasks_sha"]:
        raise ValueError("Only paper 15's development packets are supported")
    public = rows(SPLICE / "test-fast.jsonl")
    pending = []
    for task, row in zip(rows(path), public, strict=True):
        if task["id"] != row["id"]:
            raise ValueError("Task order mismatch")
        s = row["meta"]["source"]
        if s["n"] and not (
            s.get("timeouts") or s.get("aborted") or s.get("worker_timeout")
        ):
            pending.append((task_packet(task), s["n"]))
    # Measure the ambiguous subset first. The final report restores enrollment order.
    pending.sort(key=lambda entry: entry[1] == 1)
    done = rows(output) if output.exists() else []
    if [t["id"] for t in done] != [t["id"] for t, _ in pending[: len(done)]]:
        raise ValueError("Bad partial measurements")
    with output.open("a") as stream:
        for i, (task, n) in enumerate(pending):
            if i < len(done):
                continue
            value = measure(task, n)
            print(
                json.dumps(value, sort_keys=True, separators=(",", ":")),
                file=stream,
                flush=True,
            )
            if (i + 1) % 20 == 0 or i + 1 == len(pending):
                print(i + 1, "of", len(pending), "paper 15 records", flush=True)


if __name__ == "__main__":
    development(Path(sys.argv[1]), Path(sys.argv[2]))
