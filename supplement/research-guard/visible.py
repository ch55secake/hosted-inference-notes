"""Measure each clean ambiguous case once. No model replies or reserved packets."""

import argparse
import json
import sys
from pathlib import Path
from time import time_ns

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "research-splice"))
# Both modules are the unchanged dispatch and parser of study 15. The
# actual benchmark executions occur only in the original sealed workers.
from edits import unfence
from experiment import run

from diagnostic import measure, task_packet
from records import (
    HERE,
    ROUTING,
    N,
    check_record,
    confirmation_record,
    digest,
    encode,
    membership,
    rows,
    search_record,
    sha,
    skipped,
)
from rule import POLICIES, clean


def inputs(root):
    manifest = membership()
    route = json.loads(ROUTING.read_text())
    paths = root / "tasks.jsonl", root / "held.jsonl"
    assert digest(paths[0]) == manifest["tasks_sha"]
    assert digest(paths[1]) == route["local"]["digest"]
    assert len(route["choices"]) == N
    result = []
    for member, old, t, h in zip(
        manifest["items"], route["choices"], rows(paths[0]), rows(paths[1]), strict=True
    ):
        assert member[0] == old["id"] == t["id"] == h["id"] == h["event"]["id"]
        assert h["need"] == old["request"]
        c = h["event"]["confirm"]
        assert old["confirmed_sha"] == (None if h["need"] else c["sha"])
        assert h["event"]["model"] is None
        result.append((task_packet(t), h))
    return result


def confirm(task, text):
    trial = run("select", task, {"rewrite": text})
    assert trial["id"] == task["id"]
    c = trial["meta"]["rewrite"]
    answer = trial["picks"]["rewrite"]
    assert answer == unfence(text) and sha(answer) == c["sha"]
    return {
        "green": c["green"],
        "valid": c["valid"],
        "sha": c["sha"],
        "same": bool(answer and answer.rstrip() == text.rstrip()),
        "check_ms": trial["wall_ms"],
    }


def match(task, held, r):
    check_record(r)
    v = held["event"]
    assert task["id"] == held["id"] == v["id"] == r["id"]
    assert v["model"] is None
    assert r["search"] == search_record(v["search"])
    assert sha(v["source_pick"]) == r["search"]["sha"]
    assert held["need"] == ("unique" not in r["skip"])
    c = r["confirm"]
    if c:
        parsed = unfence(v["source_pick"])
        assert sha(parsed) == c["sha"]
        assert c["same"] == bool(
            parsed and parsed.rstrip() == v["source_pick"].rstrip()
        )
    if r["search"]["n"] == 1:
        assert c == confirmation_record(v["confirm"])
        if v["confirm"]:
            assert sha(v["confirm"]["text"]) == c["sha"]
    else:
        assert v["confirm"] is None


def choose(task, held, *, diagnostic=measure, checker=confirm):
    event = held["event"]
    assert event["model"] is None
    source = event["source_pick"]
    s = search_record(event["search"])
    assert sha(source) == s["sha"]
    c = event["confirm"]
    aux = {"id": task["id"], "drop": [], "probe": None}
    if clean(s) and s["n"] > 1:
        assert c is None
        aux = diagnostic(task, s["n"])
        assert aux["id"] == task["id"]
        c = checker(task, source)
    r = {**aux, "search": s, "confirm": confirmation_record(c)}
    r["skip"] = skipped(r)
    match(task, held, r)
    return r


def collect(root, directory, resume):
    if sys.platform != "darwin" or sys.version_info[:2] != (3, 13) or not __debug__:
        raise RuntimeError("Requires macOS, Python 3.13 and enabled assertions")
    data = inputs(root)
    out, receipt = directory / "choices.jsonl", directory / "choices.json"
    if receipt.exists() or out.exists() != resume:
        raise FileExistsError("Provide a fresh location or resume a partial ledger")
    directory.mkdir(exist_ok=True, parents=True)
    done = rows(out) if resume else []
    if resume:
        assert out.read_bytes().endswith(b"\n") and len(done) <= N
    for (task, h), r in zip(data[: len(done)], done, strict=True):
        match(task, h, r)
    start = time_ns()
    with out.open("a" if resume else "x") as f:
        for task, h in data[len(done) :]:
            r = choose(task, h)
            print(encode(r), file=f, flush=True)
            done.append(r)
            if len(done) % 64 == 0:
                print("Visible measurements", len(done), "of", N, flush=True)
    assert done == rows(out) and len(done) == N
    meta = {
        "start_ns": start,
        "end_ns": time_ns(),
        "resumed": resume,
        "starts": N,
        "tasks_sha": digest(root / "tasks.jsonl"),
        "held_sha": digest(root / "held.jsonl"),
        "protocol_sha": digest(HERE / "frozen.sha256"),
        "decisions_sha": digest(out),
        "skips": {k: sum(k in r["skip"] for r in done) for k in POLICIES},
    }
    with receipt.open("x") as stream:
        print(json.dumps(meta, sort_keys=True, indent=2), file=stream)
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("directory", type=Path)
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    collect(a.root, a.directory, a.resume)
