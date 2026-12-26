# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Check ordered editor arguments in separate Open-SWE-Traces repositories."""

import argparse
import json
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from decoder import EDITOR, HEADER, MAIN, Display, corpus, retrieve
from measure import digest

ARCHIVES = ("openhands", "sweagent")
SHAPES = ((1610, 900), (1610, 889))
DIGESTS = (
    "5144311d73969e9620948c0fd2065cede5bc268feb06bb48344bb31008face4f",
    "5bc6b9b451f7abb06fd1ad4bc9242a511bdfa565d1a459255bd4404b4ca281dc",
)
LABEL = re.compile(r" *[0-9]+")
WHITESPACE = re.compile(r"[ \n\r\t]*")
DECODER = json.JSONDecoder()


def skip(text, i):
    return WHITESPACE.match(text, i).end()


def first_fields(text):
    """Parse only two leading JSON pairs. No suffix validation or length test."""
    if not isinstance(text, str):
        return None
    i = 0
    fields = []
    try:
        for punctuation in ("{", ","):
            i = skip(text, i)
            if not text.startswith(punctuation, i):
                return None
            key, i = DECODER.raw_decode(text, skip(text, i + 1))
            i = skip(text, i)
            if not text.startswith(":", i):
                return None
            value, i = DECODER.raw_decode(text, skip(text, i + 1))
            if not isinstance(value, str):
                return None
            fields.append((key, value))
    except (ValueError, TypeError):
        return None
    (key, first), (second, new) = fields
    if second != "new_str":
        return None
    if key == "path" and first and "\n" not in first:
        return 0, first, new
    if key == "command" and first == "str_replace":
        return 1, None, new
    return None


def distinct(items):
    result = dict(items)
    return result if len(result) == len(items) else {}


def arguments(text):
    try:
        result = json.loads(text, object_pairs_hook=distinct)
    except (ValueError, TypeError):
        return {}
    return result if isinstance(result, dict) else {}


def visible(turn, reply, agent):
    """These records lack paired IDs. Require adjacency and literal header."""
    if turn["role"] != "assistant" or reply["role"] != "tool":
        return None
    calls = turn.get("tool_calls") or []
    if len(calls) != 1 or calls[0]["function"]["name"] != EDITOR:
        return None
    fields = arguments(calls[0]["function"]["arguments"])
    path = fields.get("path")
    if not isinstance(path, str) or not path or "\n" in path:
        return None
    op = fields.get("command")
    if op == "view":
        header = HEADER + path + ":\n"
    elif op == "str_replace":
        header = (
            f"The file {path} has been edited. "
            + HEADER
            + "a snippet of "
            + path
            + ":\n"
        )
    else:
        return None
    if agent == "sweagent":
        header = "OBSERVATION:\n" + header
    content = (reply.get("content") or "").replace("\r\n", "\n")
    if not content.startswith(header):
        return None
    lines = []
    origin = None
    for row in content[len(header) :].split("\n")[:-1]:
        label, tab, text = row.partition("\t")
        if not tab or len(label) > 12 or not LABEL.fullmatch(label):
            break
        n = int(label)
        if origin is None:
            origin = n
        if (
            n < 1
            or n != origin + len(lines)
            or label != f"{n:6d}"
            or "<response clipped>" in text
        ):
            break
        lines.append(text)
    if lines:
        return Display(path, op, "\n".join(lines), origin)
    return None


def choices(new, history):
    result = retrieve(new, corpus(history, MAIN))
    pair = result["ends"]
    return (
        result["primary"],
        result["fixed"],
        pair if pair is not None else result["fixed"],
    )


def ordered(text, memory, latest):
    prefix = first_fields(text)
    if prefix is None:
        return None
    kind, path, new = prefix
    guess = latest if kind else path
    return kind, new, guess, choices(new, memory.get(guess, ()))


def event(i, proposal, calls, fields, memory):
    """Only this diagnostic and comparison stage sees the full arguments."""
    kind, new, guess, options = proposal
    path = fields.get("path")
    known = isinstance(path, str) and bool(path) and "\n" not in path
    form = (
        ["command", "new_str", "old_str", "path"]
        if kind
        else ["path", "new_str", "old_str", "command"]
    )
    target = (
        len(calls) == 1
        and list(fields) == form
        and fields["command"] == "str_replace"
        and known
        and isinstance(fields["old_str"], str)
    )
    right = known and path == guess
    disclosed = choices(new, memory.get(path, ())) if known else (None,) * 3
    flags = [int(value is not None) for value in options]
    hits = [int(target and right and value == fields["old_str"]) for value in options]
    oracle = [int(target and value == fields["old_str"]) for value in disclosed]
    return [
        i,
        kind,
        int(target),
        int(guess is not None),
        int(right),
        *flags,
        *hits,
        *oracle,
    ]


def measure(messages, agent):
    memory = defaultdict(list)
    latest = None
    turns = editors = replacements = 0
    events = []
    for i, msg in enumerate(messages):
        if i and msg["role"] == "tool":
            block = visible(messages[i - 1], msg, agent)
            if block:
                latest = block.path
                memory[latest].append(block)
        if msg["role"] != "assistant":
            continue
        turns += 1
        calls = msg.get("tool_calls") or []
        if not calls or calls[0]["function"]["name"] != EDITOR:
            continue
        editors += 1
        raw = calls[0]["function"]["arguments"]
        proposal = ordered(raw, memory, latest)
        fields = arguments(raw)
        replacements += int(fields.get("command") == "str_replace")
        if proposal is not None:
            events.append(event(i, proposal, calls, fields, memory))
    return [turns, editors, replacements, events]


def collect(root):
    import duckdb

    paths = [root / (name + ".parquet") for name in ARCHIVES]
    for path, checksum in zip(paths, DIGESTS, strict=True):
        with path.open("rb") as source:
            h = sha256()
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                h.update(chunk)
            assert h.hexdigest() == checksum
    main = [str(root / (part + ".parquet")) for part in ("dev", "test")]
    result = []
    with duckdb.connect(config={"threads": 1, "memory_limit": "1GB"}) as db:
        db.execute(
            """
            create temporary table blocked as
            select lower(repo) r,lower(instance_id) issue from read_parquet(?)
            union all
            select lower(repo),lower(instance_id) from read_parquet(?,file_row_number=true)
            where file_row_number < 120
        """,
            [main, [str(p) for p in paths]],
        )
        for h, name in enumerate(ARCHIVES):
            found = []
            stream = db.execute(
                """
                select lower(repo),lower(instance_id),messages from read_parquet(?)
                where lower(repo) not in (select r from blocked)
                  and lower(instance_id) not in (select issue from blocked)
            """,
                [str(paths[h])],
            )
            while batch := stream.fetchmany(8):
                for repo, issue, messages in batch:
                    found.append(
                        (h, digest(repo), digest(issue), measure(messages, name))
                    )
            assert len(found) == len({r[2] for r in found}) == SHAPES[h][0]
            assert len({r[1] for r in found}) == SHAPES[h][1]
            result.extend(found)
            print(name, len(found), flush=True)
    repos = {x: i for i, x in enumerate(sorted({r[1] for r in result}))}
    issues = {x: i for i, x in enumerate(sorted({r[2] for r in result}))}
    assert (len(repos), len(issues)) == (1258, 3046)
    return [
        [agent, repos[r], issues[i], *stats] for agent, r, i, stats in sorted(result)
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    data = collect(args.root)
    with args.out.open("x") as out:
        for row in data:
            print(json.dumps(row, separators=(",", ":")), file=out)
