# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1"]
# ///
"""Score one inert token prediction at a time. Archive records are never run."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-toolrounds"))

SEGMENT = r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*"
NAME = re.compile(r"/workspace/(" + SEGMENT + ")/(" + SEGMENT + r"\.py)")
STUB = "<tool_call>\n<function=execute_bash>\n<parameter=command>\ncd /workspace/"
END = "\n</parameter>\n</function>\n</tool_call><|im_end|>"


def digest(s):
    return sha256(s.encode()).hexdigest()


def event(turn, receipt):
    if turn["role"] != "assistant" or receipt["role"] != "tool":
        return None
    if receipt["name"] != "str_replace_editor":
        return None
    batch = turn.get("tool_calls") or []
    if len(batch) != 1:
        return None
    item = batch[0]
    if not item.get("id") or item["id"] != receipt.get("tool_call_id"):
        return None
    if item["function"]["name"] != "str_replace_editor":
        return None
    try:
        fields = json.loads(item["function"]["arguments"])
    except (ValueError, TypeError):
        return None
    if not isinstance(fields, dict) or set(fields) != {"path", "command", "file_text"}:
        return None
    if fields["command"] != "create" or not isinstance(fields["path"], str):
        return None
    path = fields["path"]
    if not isinstance(fields["file_text"], str) or not fields["file_text"]:
        return None
    if not NAME.fullmatch(path):
        return None
    if receipt["content"] != "File created successfully at: " + path:
        return None
    return fields


def drafted_ids(path, encode):
    """The static historical template. Only token IDs leave this function."""
    parts = NAME.fullmatch(path)
    if not parts:
        raise ValueError("Ineligible display path")
    parent, file = parts.groups()
    return encode(STUB + parent + " && python " + file + END)


def common(a, b):
    return next(
        (i for i, pair in enumerate(zip(a, b)) if pair[0] != pair[1]),
        min(len(a), len(b)),
    )


def measure(repo, issue, messages, encode, render):
    steps = 0
    generated = 0
    probes = []
    stub = encode(STUB)
    for i, m in enumerate(messages):
        if m["role"] != "assistant":
            continue
        steps += 1
        ids = encode(render(m))
        generated += len(ids)
        t = event(messages[i - 2], messages[i - 1]) if i >= 2 else None
        if t is None:
            continue
        draft = drafted_ids(t["path"], encode)
        info = (
            i,
            len(ids),
            len(draft),
            common(ids, draft),
            common(ids, stub),
            int(bool((m.get("content") or "").strip())),
        )
        probes.append(info)
    return [digest(repo), digest(issue), steps, generated, probes]


def ledger(root, split):
    import qwen
    from inputs import connection, rows

    tokenizer = qwen.Counter(root).encoder

    def encode(text):
        return tokenizer.encode(text).ids

    with connection() as db:
        items = rows(
            db.execute(
                "select repo, instance_id, trajectory from read_parquet(?)",
                [str(root / (split + ".parquet"))],
            )
        )
        records = []
        for repo, issue, messages in items:
            records.append(measure(repo, issue, messages, encode, qwen.assistant))
            if len(records) % 500 == 0:
                print(split, len(records), flush=True)
    return sorted(records)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("split", choices=("dev", "test"))
    p.add_argument("out", type=Path)
    a = p.parse_args()
    data = ledger(a.root, a.split)
    with a.out.open("x") as f:
        for r in data:
            print(json.dumps(r, separators=(",", ":")), file=f)
    print("Scored", len(data), "issues", flush=True)
