"""Isolated task reader. Receipts contain only explicit commands and byte counts."""
import json
import re
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIMIT = 12288


def digest(text):
    return sha256(text.encode()).hexdigest()


def read(source, selectors):
    if not selectors:
        raise ValueError("give at least one range or search")
    rows = source.splitlines()
    indices = set()
    for s in selectors:
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", s)
        if m:
            a = max(1, int(m[1]))
            b = min(len(rows), int(m[2] or m[1]))
            if b < a:
                raise ValueError("invalid range")
            indices.update(range(a, b+1))
        else:
            query = s.removeprefix("=").casefold()
            if not query:
                raise ValueError("empty selector")
            indices.update(n for n, line in enumerate(rows, start=1)
                           if query in line.casefold())
    out = []
    left = LIMIT
    for n in sorted(indices):
        line = f"{n:>4} | {rows[n-1]}\n"
        if len(line.encode()) > left:
            out.append("[display limit reached]\n")
            break
        out.append(line)
        left -= len(line.encode())
    return "".join(out) or "[no matching source lines]\n"


def apply_edits(source, edits):
    if not isinstance(edits, list) or not edits or len(edits) > 24:
        raise ValueError("expected a nonempty JSON list of at most 24 edits")
    spans = []
    for j, edit in enumerate(edits, 1):
        if (not isinstance(edit, dict) or set(edit) != {"old", "new"}
                or not all(isinstance(k, str) for k in edit.values())):
            raise ValueError(f"edit {j} requires strings old and new")
        old, new = edit["old"], edit["new"]
        if not old or source.count(old) != 1 or old == new:
            raise ValueError(f"edit {j} requires a unique original substring and a change")
        pos = source.index(old)
        spans.append((pos, pos + len(old), new))
    last = len(source)
    for a, b, new in sorted(spans, reverse=True):
        if b > last:
            raise ValueError("edits overlap")
        source = source[:a] + new + source[b:]
        last = a
    return source


def main(args):
    if (ROOT / "answer.json").exists():
        raise SystemExit("submission closed")
    text = (ROOT / "task.txt").read_text()
    item = {"cmd": args, "ok": True}
    try:
        if args == ["issue"]:
            reply = (ROOT / "issue.txt").read_text()
        elif args[:1] == ["read"]:
            reply = read(text, args[1:])
        elif args == ["submit"]:
            body = sys.stdin.read()
            item["attempt"] = body
            answer = json.loads(body)
            apply_edits(text, answer)
            with (ROOT / "answer.json").open("x") as f:
                json.dump(answer, f, ensure_ascii=False, indent=2)
            reply = "Recorded.\n"
        else:
            raise ValueError("expected issue, read or submit")
    except ValueError as exc:
        reply = str(exc) + "\n"
        item["ok"] = False
    item.update(size=len(reply.encode()), sha256=digest(reply))
    with (ROOT / "receipts.jsonl").open("a") as log:
        log.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(reply, end="")
    return 0 if item["ok"] else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
