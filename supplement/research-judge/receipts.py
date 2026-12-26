"""Project archive observations into shell status headers. Never run a tool."""

import json
import re
from collections import Counter, defaultdict
from hashlib import sha256
from typing import NamedTuple

from fetch import MODEL, check

TOOLS = frozenset({"exec_command", "write_stdin"})
LABELS = frozenset({MODEL, "openai/" + MODEL})
WALL = r"Wall time: [0-9]+(?:\.[0-9]+)? seconds\n"
DIRECT = re.compile(
    r"\AChunk ID: [A-Za-z0-9]+\n"
    + WALL
    + r"Process (?:exited with code (-?[0-9]+)|running with session ID [0-9]+)\n"
    r"Original token count: [0-9]+\nOutput:(?:\n|\Z)"
)
WRAPPER = re.compile(
    r"\A" + WALL + r"Output:\nExit code: (-?[0-9]+)\n" + WALL + r"Output:(?:\n|\Z)"
)


class Status(NamedTuple):
    kind: str
    code: int | None


UNKNOWN = Status("unknown", None)
RUNNING = Status("running", None)


def parse(text):
    """No searching or pattern matching outside the fixed-position metadata."""
    if isinstance(text, str):
        direct = DIRECT.match(text)
        if direct:
            return RUNNING if direct[1] is None else Status("direct", int(direct[1]))
        wrapped = WRAPPER.match(text)
        if wrapped:
            return Status("wrapped", int(wrapped[1]))
    return UNKNOWN


def independent(text):
    """Literal-field audit. Read at most the five anchored header lines."""

    def natural(s):
        return s and s.isascii() and s.isdecimal()

    def integer(s):
        return natural(s.removeprefix("-"))

    def timing(line):
        if not line.startswith("Wall time: ") or not line.endswith(" seconds"):
            return False
        val = line[11:-8]
        return val.count(".") <= 1 and all(natural(v) for v in val.split("."))

    if not isinstance(text, str) or not text.startswith(("Chunk ID: ", "Wall time: ")):
        return UNKNOWN
    lines = []
    i = 0
    for _ in range(5):
        j = text.find("\n", i)
        if j == -1:
            lines.append(text[i:])
            break
        lines.append(text[i:j])
        i = j + 1
    if len(lines) != 5 or lines[-1] != "Output:":
        return UNKNOWN
    first, second, third, fourth, _ = lines
    if first.startswith("Chunk ID: "):
        chunk = first.removeprefix("Chunk ID: ")
        if not (chunk.isascii() and chunk.isalnum() and timing(second)):
            return UNKNOWN
        prefix = "Original token count: "
        if not fourth.startswith(prefix) or not natural(fourth[len(prefix) :]):
            return UNKNOWN
        for key, pred in [
            ("Process exited with code ", integer),
            ("Process running with session ID ", natural),
        ]:
            if third.startswith(key) and pred(third[len(key) :]):
                return Status("direct", int(third[len(key) :])) if pred is integer else RUNNING
    if timing(first) and second == "Output:" and timing(fourth):
        key = "Exit code: "
        if third.startswith(key) and integer(third[len(key) :]):
            return Status("wrapped", int(third[len(key) :]))
    return UNKNOWN


def match_events(events, counts):
    """Pair only unique prior requests, retaining order of the results."""
    requests = defaultdict(list)
    responses = Counter()
    for pos, (kind, uid, data) in enumerate(events):
        if kind == "request":
            requests[uid].append((pos, data))
            if data in TOOLS:
                counts[data] += 1
        else:
            check(kind == "result", "bad event")
            responses[uid] += 1
    output = []
    for pos, (kind, uid, data) in enumerate(events):
        if kind != "result":
            continue
        counts["all_results"] += 1
        if not isinstance(uid, str) or not uid or len(requests[uid]) != 1 or responses[uid] != 1:
            counts["unmatched_or_ambiguous_results"] += 1
            continue
        prior, tool = requests[uid][0]
        if prior >= pos:
            counts["out_of_order"] += 1
            continue
        if tool not in TOOLS:
            counts["non_shell"] += 1
            continue
        known = parse(data)
        check(known == independent(data), "receipt parsers disagree")
        output.append(known)
        counts[known.kind] += 1
        if known.code is not None:
            counts["nonzero"] += known.code != 0
        counts["matched"] += 1
    counts["shell_requests_without_unique_match"] += sum(
        tool in TOOLS for req in requests.values() for _, tool in req
    ) - len(output)
    n = sum(r.code is not None for r in output)
    counts["no_exits"] += n == 0
    counts["below_three_exits"] += n < 3
    counts["last_receipt_running"] += bool(output) and output[-1].kind == "running"
    counts["last_receipt_unknown"] += bool(output) and output[-1].kind == "unknown"
    counts["trials"] += 1
    return tuple(output)


NATIVE = re.compile(
    rb'^\{"timestamp":"[^"]*","ordinal":[0-9]+,"type":"(?:session_meta"|turn_context"|response_item","payload":\{"type":"function_call(?:_output)?")'
)


def native(raw, counts):
    """Read only native headers, turn labels, tool IDs/names and receipt headers."""
    events = []
    sessions = []
    versions = []
    turns = []
    for line in raw.splitlines():
        if not NATIVE.match(line):
            continue
        evt = json.loads(line)
        p = evt["payload"]
        if evt["type"] == "session_meta":
            sessions.append(p["session_id"])
            versions.append(p.get("cli_version"))
        elif evt["type"] == "turn_context":
            turns.append((p.get("model"), p.get("effort")))
        elif evt["type"] == "response_item" and p["type"] == "function_call":
            events.append(("request", p.get("call_id"), p.get("name")))
        elif evt["type"] == "response_item" and p["type"] == "function_call_output":
            events.append(("result", p.get("call_id"), p.get("output")))
    check(len(sessions) == 1 and sessions[0], "native session count")
    counts["turn_labels"] += len(turns)
    good = (
        versions == ["0.166.0"]
        and bool(turns)
        and all(model in LABELS and effort == "high" for model, effort in turns)
    )
    counts["strict_labels"] += good
    return match_events(events, counts), good, sha256(sessions[0].encode()).hexdigest()


def atif(raw, identity, counts):
    d = json.loads(raw)
    events = []
    agent = d["agent"]
    check(d["schema_version"] == identity["schema"] == "ATIF-v1.7", "unexpected ATIF version")
    check(
        (agent["name"], agent["version"], agent["model_name"])
        == (identity["agent"], identity["version"], identity["header"]),
        "ATIF header disagrees",
    )
    names = Counter()
    for step in d["steps"]:
        if step["source"] != "agent":
            continue
        names[step.get("model_name") or ""] += 1
        for call in step.get("tool_calls") or []:
            events.append(("request", call.get("tool_call_id"), call.get("function_name")))
        for result in (step.get("observation") or {}).get("results") or []:
            events.append(("result", result.get("source_call_id"), result.get("content")))
    session = sha256(d["session_id"].encode()).hexdigest()
    check(
        names == identity["names"] and session == identity["session_digest"],
        "ATIF identity mismatch",
    )
    good = (
        agent["name"] == "codex"
        and agent["version"] == "0.177.1"
        and agent["model_name"] in LABELS
        and bool(names)
        and set(names) <= LABELS
    )
    counts["step_labels"] += sum(names.values())
    counts["strict_labels"] += good
    return match_events(events, counts), good, session


def errors(history, n=3, direct=False, pessimistic=False):
    """Only count known exits unless the declared unknown-as-error option is on."""
    outcomes = []
    for status in history:
        if status.kind == "direct" or status.kind == "wrapped" and not direct:
            outcomes.append(status.code != 0)
        elif pessimistic and status.kind == "unknown":
            outcomes.append(True)
    return sum(outcomes[-n:] if n is not None else outcomes)
