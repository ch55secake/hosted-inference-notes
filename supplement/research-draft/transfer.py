# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Measure argument matches and presence flags only, without token assumptions."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from transitions import SEGMENT
from inputs import connection, rows

PATH = re.compile(r"(?:/" + SEGMENT + r")+/" + SEGMENT + r"\.py")
BLOCK = re.compile(r"<function=(str_replace_editor|bash)>(.*?)</function>\s*$", re.S)
FIELD = re.compile(r"<parameter=([a-z_]+)>(.*?)</parameter>", re.S)


def decode(msg, xml):
    text = msg.get("content") or ""
    if msg["role"] != "assistant":
        return None
    if xml:
        f = BLOCK.search(text)
        if not f or text.count("<function=") != 1:
            return None
        pairs = FIELD.findall(f[2])
        if len(pairs) != len(dict(pairs)) or FIELD.sub("", f[2]).strip():
            return None
        return f[1], {k: v.strip() for k, v in pairs}, bool(text[: f.start()].strip())
    calls = msg.get("tool_calls") or []
    if len(calls) != 1:
        return None
    f = calls[0]["function"]
    try:
        a = json.loads(f["arguments"])
    except (ValueError, TypeError):
        return None
    if isinstance(a, dict):
        return f["name"], a, bool(text.strip())
    return None


def summarize(messages, agent):
    xml = agent == "smith"
    marker = "" if agent == "openhands" else "OBSERVATION:\n"
    tool = "execute_bash" if agent == "openhands" else "bash"
    c = Counter(assistant=sum(r["role"] == "assistant" for r in messages))
    for before, receipt, after in zip(
        messages[:-2], messages[1:-1], messages[2:], strict=True
    ):
        if (
            receipt["role"] != ("user" if xml else "tool")
            or after["role"] != "assistant"
        ):
            continue
        s = (receipt["content"] or "").replace("\r\n", "\n").strip()
        if not s.startswith(marker + "File created successfully at: "):
            continue
        result = decode(before, xml)
        if not result or result[0] != "str_replace_editor":
            continue
        a = result[1]
        if set(a) != {"command", "file_text", "path"} or a["command"] != "create":
            continue
        if not isinstance(a["file_text"], str) or not a["file_text"]:
            continue
        path = a["path"]
        if not isinstance(path, str) or not PATH.fullmatch(path):
            continue
        if s != marker + "File created successfully at: " + path:
            continue
        c["eligible"] += 1
        parent, _, name = path.rpartition("/")
        candidate = decode(after, xml)
        if not candidate or candidate[0] != tool:
            continue
        c["same_tool"] += 1
        _, fields, said = candidate
        if len(fields) != 1 or not isinstance(fields.get("command"), str):
            continue
        cmd = fields["command"]
        c["only_absolute"] += int(cmd == "python " + path)
        c["only_base"] += int(cmd == "python " + name)
        if cmd != "cd " + parent + " && python " + name:
            continue
        thought = bool((after.get("reasoning_content") or "").strip())
        c["match"] += 1
        c["prose"] += int(said)
        c["reasoning"] += int(thought)
        c["both"] += int(said and thought)
        c["neither"] += int(not (said or thought))
    return [c[v] for v in FIELDS]


FIELDS = (
    "assistant",
    "eligible",
    "same_tool",
    "match",
    "prose",
    "reasoning",
    "both",
    "neither",
    "only_absolute",
    "only_base",
)


def collect(root, agent):
    with connection() as db:
        if agent == "smith":
            paths = [str(root / f"train-{i:05d}-of-00008.parquet") for i in range(8)]
            # Exactly the selection used in the earlier EOF transfer.
            db.execute(
                """
                create temporary table keepers as
                select filename, file_row_number, instance_id, traj_id
                from read_parquet(?, filename=true, file_row_number=true)
                where instance_id not in (select instance_id from read_parquet(?))
                qualify row_number() over (partition by instance_id
                    order by sha256(traj_id),filename,file_row_number)=1
                """,
                [paths[1:], paths[0]],
            )
            items = db.execute(
                """
                select d.messages from read_parquet(?,filename=true,file_row_number=true) d
                join keepers using (filename,file_row_number,instance_id,traj_id)
                """,
                [paths[1:]],
            )
        else:
            items = db.execute(
                "select messages from read_parquet(?)",
                [str(root / (agent + ".parquet"))],
            )
        return sorted(summarize(messages, agent) for (messages,) in rows(items))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    counts = {}
    for agent in ("smith", "openhands", "sweagent"):
        counts[agent] = collect(a.root, agent)
        print(agent, len(counts[agent]), flush=True)
    with a.output.open("x") as f:
        for agent, records in counts.items():
            for rec in records:
                print(json.dumps([agent, *rec], separators=(",", ":")), file=f)
