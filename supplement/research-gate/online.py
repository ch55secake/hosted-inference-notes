"""Run the live gate, spend a saved-call budget and finally fill in shadow answers.

The controller reads task packets and earlier visible decisions only. The
separate audit consumes the completed journals. No grading data are loaded.
"""

import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns, time_ns

from router import Decision, Proposal, Search, first_pass, retry_indices

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-splice"))

sys.path.insert(0, str(HERE.parent / "research-address"))
from checkpoint import verify_snapshot
from deadline import search
from experiment import rows, run

PHASES = ("first", "budget", "shadow")


def digest(text):
    return sha256(text.encode()).hexdigest() if text is not None else None


def file_digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False)


def record(path, obj):
    with path.open("a") as f:
        print(encode(obj), file=f, flush=True)


def checked(task, text):
    r = run("select", task, {"rewrite": text})
    p = r["picks"]["rewrite"]
    m = r["meta"]["rewrite"]
    assert m["sha"] == digest(p)
    return dict(
        text=p, check_ms=r["wall_ms"], **{k: m[k] for k in ("valid", "green", "sha")}
    )


def proposal(r):
    return Proposal(r["text"], r["green"])


def as_decision(r):
    return Decision(
        proposal(r["model"] or r["confirm"]), requested=r["model"] is not None
    )


def first(task, ask, old=None, *, finder=search, checker=checked, stage=None):
    fields = {"id": task["id"], "confirm": None, "model": None}

    def original():
        if old is None:
            text, log = finder(task, task["source"], True)
            assert digest(text) == log["sha"]
            info = {k: log[k] for k in ("n", "sha", "wall_ms")}
            for k in ("examined", "runs", "timeouts"):
                info[k] = log.get(k, 0)
            for k in ("aborted", "worker_timeout"):
                info[k] = bool(log.get(k))
            info["first_index"] = log["labels"][0]["trial"] if log["n"] else None
            fields["search"] = info
            fields["source_pick"] = text
        else:
            assert task["id"] == old["id"]
            fields["search"] = info = old["search"]
            fields["source_pick"] = text = old["source_pick"]
            assert digest(text) == info["sha"]
        return Search(
            text, info["n"], info["timeouts"], info["aborted"] or info["worker_timeout"]
        )

    def confirm(text):
        item = checker(task, text) if old is None else old["confirm"]
        fields["confirm"] = item
        item["same"] = bool(item["text"] and item["text"].rstrip() == text.rstrip())
        return proposal(item)

    def request():
        if stage is not None:
            stage(dict(fields))
        fields["model"] = ask(task)
        return proposal(fields["model"])

    d = first_pass(original, confirm, request, has_examples=bool(task["examples"]))
    assert d == as_decision(fields)
    if old is not None:
        assert d.requested == (old["model"] is not None)
    return fields


def indices(tasks, initial, phase):
    if phase == "first":
        return list(range(len(tasks)))
    decisions = list(map(as_decision, initial))
    if phase == "budget":
        return retry_indices(decisions)
    if phase == "shadow":
        return [i for i, r in enumerate(decisions) if not r.requested]
    raise ValueError(phase)


class Caller:
    """Append each raw reply before parsing it. Verify the template when resuming."""

    def __init__(self, model, tok, journal):
        self.model = model
        self.tok = tok
        self.journal = journal
        past = rows(journal) if journal.exists() else []
        self.done = {r["id"]: r for r in past}
        assert len(self.done) == len(past)
        self.order = []

    def __call__(self, task, previous=None):
        from generate import call, prompt
        from retry import ASK

        key = task["id"]
        assert key not in self.order
        self.order.append(key)
        messages = prompt(task, "rewrite")
        feedback_ms = 0.0
        if previous is not None:
            assert not previous["green"]
            reply = previous["raw"]
            assert digest(reply) == previous["call"]["answer_sha"]
            note = run("feedback", task, previous["text"])
            feedback_ms = note["wall_ms"]
            messages.extend(
                [
                    dict(role="assistant", content=reply),
                    dict(role="user", content=note["note"] + ASK),
                ]
            )
        rendered = self.tok.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        if key not in self.done:
            t0 = time_ns()
            answer = call(self.model, self.tok, messages, 512)
            entry = dict(
                id=key, start_ns=t0, end_ns=time_ns(), feedback_ms=feedback_ms, **answer
            )
            record(self.journal, entry)
            self.done[key] = entry
        entry = self.done[key]
        assert entry["answer_sha"] == digest(entry["text"])
        assert entry["prompt_sha"] == digest(rendered)
        item = checked(task, entry["text"])
        item["raw"] = entry["text"]
        item["call"] = {k: v for k, v in entry.items() if k not in ("id", "text")}
        return item


def pending_choice(phase, finished, call_ids, next_id, routes):
    """A crash can leave at most one issued request outside the event journal."""
    closed = [r["id"] for r in finished if r["model"] is not None]
    open_order = closed + ([next_id] if next_id is not None else [])
    if call_ids != closed and call_ids != open_order:
        raise ValueError("Call log out of order")
    if phase != "first":
        return None
    planned = [r["id"] for r in routes]
    if planned != closed and planned != open_order:
        raise ValueError("Decision log out of order")
    if len(planned) < len(call_ids):
        raise ValueError("Missing pre-call choice")
    prior = [dict(r, model=None) for r in finished if r["model"] is not None]
    if prior != routes[: len(closed)]:
        raise ValueError("Pre-call choices disagree with saved events")
    if planned != closed:
        if routes[-1]["model"] is not None:
            raise ValueError("Unexpected model reply in pre-call log")
        return routes[-1]
    return None


def execute(root, size, model_path, resume):
    from generate import call, load, prompt

    if not __debug__:
        raise RuntimeError("Enable assertions")
    for item in (HERE / "frozen.sha256").read_text().splitlines():
        expected, name = item.split()
        assert file_digest(HERE / name) == expected, name
    signature = verify_snapshot(model_path, size)
    tasks_path = root / "tasks.jsonl"
    assert (
        file_digest(tasks_path)
        == json.loads((HERE / "membership.json").read_text())["tasks_sha"]
    )
    tasks = rows(tasks_path)
    assert all(len(r["examples"]) == 4 for r in tasks)
    folder = root / size
    folder.mkdir(exist_ok=resume)
    startup_log = folder / "startup.jsonl"
    if startup_log.exists() and any(r["model"] != signature for r in rows(startup_log)):
        raise ValueError("Model mismatch")
    old = None
    if size == "4":
        src = root / "7" / "first.jsonl"
        meta = json.loads(src.with_suffix(".json").read_text())
        assert file_digest(src) == meta["digest"]
        old = rows(src)
    startup = perf_counter_ns()
    model, tok = load(str(model_path.resolve()))
    warmup = dict(
        goal="Print the sum of two integers on one line.",
        examples=[("1 2", "3")],
        source="a,b=map(int,input().split())\nprint(a-b)\n",
    )
    for _ in range(2):
        call(model, tok, prompt(warmup, "rewrite"), 64)
    record(
        startup_log,
        {"model": signature, "ms": round((perf_counter_ns() - startup) / 1e6, 3)},
    )
    initial = None
    for phase in PHASES:
        path = folder / (phase + ".jsonl")
        receipt = folder / (phase + ".json")
        journal = folder / (phase + "-calls.jsonl")
        routes = folder / "routes.jsonl"
        sequence = indices(tasks, initial, phase)
        events = rows(path) if path.exists() else []
        assert [t["id"] for t in events] == [
            tasks[i]["id"] for i in sequence[: len(events)]
        ]
        if not receipt.exists():
            t0 = time_ns()
            had_prior = path.exists() or journal.exists()
            if had_prior and not resume:
                raise FileExistsError(path)
            path.touch(exist_ok=True)
            journal.touch(exist_ok=True)
            ask = Caller(model, tok, journal)
            if phase == "first":
                routes.touch(exist_ok=True)
            next_id = (
                tasks[sequence[len(events)]]["id"]
                if len(events) < len(sequence)
                else None
            )
            pending = pending_choice(
                phase,
                events,
                list(ask.done),
                next_id,
                rows(routes) if phase == "first" else [],
            )
            for offset, i in enumerate(sequence):
                task = tasks[i]
                if offset < len(events):
                    if events[offset]["model"]:
                        ask.order.append(task["id"])
                    continue
                if phase == "first":
                    if pending is None:
                        item = first(
                            task,
                            ask,
                            None if old is None else old[i],
                            stage=lambda event: record(routes, event),
                        )
                    else:
                        assert pending["id"] == task["id"]
                        item = dict(pending, model=ask(task))
                        pending = None
                else:
                    prior = initial[i]["model"] if phase == "budget" else None
                    item = {"id": task["id"], "model": ask(task, prior)}
                record(path, item)
                events.append(item)
                if len(events) % 12 == 0 or len(events) == len(sequence):
                    print(size, phase, len(events), "of", len(sequence), flush=True)
            end = time_ns()
            assert list(ask.done) == ask.order
            assert events == rows(path)
            meta = dict(
                start_ns=t0,
                end_ns=end,
                resumed=had_prior,
                calls=len(ask.order),
                starts=len(events),
                digest=file_digest(path),
                log_digest=file_digest(journal),
                routes_digest=file_digest(routes) if phase == "first" else None,
            )
            with receipt.open("x") as f:
                print(encode(meta), file=f, flush=True)
        meta = json.loads(receipt.read_text())
        assert meta["digest"] == file_digest(path)
        assert meta["log_digest"] == file_digest(journal)
        assert meta["starts"] == len(sequence) == len(events)
        assert meta["calls"] == len(rows(journal))
        if phase == "first":
            assert file_digest(routes) == meta["routes_digest"]
            initial = events
        print("Closed", size, phase, meta["calls"], meta["digest"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("size", choices=("7", "4"))
    p.add_argument("model", type=Path)
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    execute(a.root, a.size, a.model, a.resume)
