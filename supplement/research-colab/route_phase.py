"""Keep search, feedback and validation local and send only reached prompts.

Close each phase before preparing another. The cloud only sees messages for
real model requests, never the reserved checks, selected labels or solutions.
"""

import argparse
import json
import sys
from pathlib import Path
from time import time_ns

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
GATE = BASE / "research-gate"
sys.path.insert(0, str(GATE))
sys.path.insert(0, str(BASE / "research-address"))

from checkpoint import signature
from online import (
    PHASES,
    checked,
    digest,
    encode,
    file_digest,
    first,
    indices,
    record,
    rows,
    run,
)


class Pending(Exception):
    """Pause exactly at the visible request decision."""


def save_once(path, items):
    data = "".join(encode(r) + "\n" for r in items)
    if path.exists():
        assert path.read_text() == data, path
    else:
        with path.open("x") as f:
            f.write(data)


def hold(task, *, finder=None, checker=None):
    def pause(event):
        raise Pending(event)

    def forbidden(*args):
        raise RuntimeError("No model runs while routing")

    kwargs = {}
    if finder is not None:
        kwargs["finder"] = finder
    if checker is not None:
        kwargs["checker"] = checker
    try:
        item = first(task, forbidden, stage=pause, **kwargs)
        need = False
    except Pending as e:
        item = e.args[0]
        need = True
    c = item["confirm"]
    assert item["model"] is None
    assert need == (not (c and c["same"] and c["green"]))
    return {"id": task["id"], "need": need, "event": item}


def tasks(root):
    for line in (GATE / "frozen.sha256").read_text().splitlines():
        hash_, name = line.split()
        assert file_digest(GATE / name) == hash_, name
    file = root / "tasks.jsonl"
    assert (
        file_digest(file)
        == json.loads((GATE / "membership.json").read_text())["tasks_sha"]
    )
    return rows(file)


def routes(root, resume):
    data = tasks(root)
    dst = root / "held.jsonl"
    if dst.exists() and not resume:
        raise FileExistsError(dst)
    started = time_ns()
    if dst.exists():
        assert dst.read_bytes().endswith(b"\n")
    done = rows(dst) if dst.exists() else []
    assert [r["id"] for r in done] == [r["id"] for r in data[: len(done)]]
    for t in data[len(done) :]:
        e = hold(t)
        record(dst, e)
        done.append(e)
        if len(done) % 24 == 0:
            print("Local decisions", len(done), flush=True)
    assert done == rows(dst) and len(done) == len(data)
    seal = {
        "start_ns": started,
        "end_ns": time_ns(),
        "digest": file_digest(dst),
        "n": len(done),
        "sent": sum(i["need"] for i in done),
        "resume": resume,
    }
    save_once(root / "held.json", [seal])
    print("Committed local decisions", file_digest(root / "held.json"), flush=True)


def previous(root, size, phase):
    folder = root / size
    if phase == "first" and size == "4":
        # The second reader must use the very same route.
        assert (root / "7/shadow.json").is_file()
    for prev in PHASES[: PHASES.index(phase)]:
        info = json.loads((folder / (prev + ".json")).read_text())
        assert info["digest"] == file_digest(folder / (prev + ".jsonl"))
        assert info["log_digest"] == file_digest(folder / (prev + "-calls.jsonl"))
    frozen = json.loads((root / "held.json").read_text())
    assert frozen["digest"] == file_digest(root / "held.jsonl")
    held = rows(root / "held.jsonl")
    assert len(held) == frozen["n"] and sum(r["need"] for r in held) == frozen["sent"]
    initial = rows(folder / "first.jsonl") if phase != "first" else None
    return held, initial


def schedule(data, held, initial, phase):
    assert [r["id"] for r in held] == [t["id"] for t in data]
    if phase == "first":
        return [i for i, h in enumerate(held) if h["need"]]
    assert [e["model"] is not None for e in initial] == [h["need"] for h in held]
    return indices(data, initial, phase)


def prepare(root, size, phase, tok):
    from generate import prompt
    from retry import ASK

    data = tasks(root)
    held, initial = previous(root, size, phase)
    folder = root / size
    folder.mkdir(exist_ok=True)
    if phase == "first":
        save_once(folder / "routes.jsonl", [h["event"] for h in held if h["need"]])
    path = folder / (phase + "-requests.jsonl")
    seq = schedule(data, held, initial, phase)
    existing = rows(path) if path.exists() else []
    assert [e["id"] for e in existing] == [data[i]["id"] for i in seq[: len(existing)]]
    for i in seq[len(existing) :]:
        t = data[i]
        messages = prompt(t, "rewrite")
        feedback = 0.0
        if phase == "budget":
            answer = initial[i]["model"]
            assert not answer["green"] and answer["call"]["answer_sha"] == digest(
                answer["raw"]
            )
            note = run("feedback", t, answer["text"])
            feedback = note["wall_ms"]
            messages.extend(
                [
                    {"role": "assistant", "content": answer["raw"]},
                    {"role": "user", "content": note["note"] + ASK},
                ]
            )
        rendered = tok.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        record(
            path,
            {
                "id": t["id"],
                "messages": messages,
                "prompt_sha": digest(rendered),
                "feedback_ms": feedback,
            },
        )
    path.touch(exist_ok=True)
    assert len(rows(path)) == len(seq)
    print("Ready", size, phase, len(seq), file_digest(path), flush=True)


def close(root, size, phase, tok):
    data = tasks(root)
    held, initial = previous(root, size, phase)
    seq = schedule(data, held, initial, phase)
    folder = root / size
    req = folder / (phase + "-requests.jsonl")
    callfile = folder / (phase + "-calls.jsonl")
    info = json.loads((folder / (phase + "-remote.json")).read_text())
    assert info["source"] == file_digest(req)
    assert info["size"] == size and info["model"] == signature(size)
    assert info["log_digest"] == file_digest(callfile) and info["calls"] == len(seq)
    pos = info["start_ns"]
    order = [data[i]["id"] for i in seq]
    selected = {}
    for key, r, c in zip(order, rows(req), rows(callfile), strict=True):
        assert key == r["id"] == c["id"] and key not in selected
        prompt = tok.apply_chat_template(
            r["messages"], tokenize=False, add_generation_prompt=True
        )
        assert r["prompt_sha"] == c["prompt_sha"] == digest(prompt)
        assert (
            r["feedback_ms"] == c["feedback_ms"]
            and digest(c["text"]) == c["answer_sha"]
        )
        assert pos <= c["start_ns"] <= c["end_ns"] <= info["end_ns"]
        pos = c["end_ns"]
        selected[key] = c
    path = folder / (phase + ".jsonl")
    cases = list(range(len(data))) if phase == "first" else seq
    past = rows(path) if path.exists() else []
    assert [e["id"] for e in past] == [data[i]["id"] for i in cases[: len(past)]]
    for i in cases[len(past) :]:
        t = data[i]
        row = (
            dict(held[i]["event"])
            if phase == "first"
            else {"id": t["id"], "model": None}
        )
        if t["id"] in selected:
            c = selected[t["id"]]
            answer = checked(t, c["text"])
            answer["raw"] = c["text"]
            answer["call"] = {k: v for k, v in c.items() if k not in ("id", "text")}
            row["model"] = answer
        else:
            assert phase == "first" and not held[i]["need"]
        record(path, row)
    path.touch(exist_ok=True)
    events = rows(path)
    assert len(events) == len(cases)
    assert [e["id"] for e in events if e["model"] is not None] == order
    output = {
        k: info[k] for k in ("start_ns", "end_ns", "resumed", "log_digest", "calls")
    }
    output.update(
        digest=file_digest(path),
        starts=len(cases),
        routes_digest=file_digest(folder / "routes.jsonl")
        if phase == "first"
        else None,
    )
    startups = []
    for p in PHASES[: PHASES.index(phase) + 1]:
        src = folder / (p + "-remote.json")
        startups.extend(json.loads(src.read_text())["startup"])
    if phase == "shadow":
        save_once(folder / "startup.jsonl", startups)
    save_once(folder / (phase + ".json"), [output])
    print("Closed", size, phase, len(seq), file_digest(path), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("mode", choices=("route", "prepare", "close"))
    p.add_argument("--size", choices=("7", "4"))
    p.add_argument("--phase", choices=PHASES)
    p.add_argument("--model", type=Path)
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    if a.mode == "route":
        routes(a.root, a.resume)
    else:
        import mlx.core as mx

        mx.set_default_device(mx.cpu)
        from checkpoint import verify_snapshot
        from mlx_lm.utils import load_tokenizer

        assert a.model and a.phase and a.size
        verify_snapshot(a.model, a.size)
        tokenizer = load_tokenizer(a.model.resolve())
        (prepare if a.mode == "prepare" else close)(a.root, a.size, a.phase, tokenizer)
