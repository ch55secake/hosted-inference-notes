"""Exploratory audit of interval length, interpreter exclusions and reused source."""

import ast
import json
import sys
import warnings
from collections import Counter
from hashlib import sha256
from pathlib import Path

from edits import parse
from experiment import rows


def inspect(text, meta):
    assert (sha256(text.encode()).hexdigest() if text is not None else None) == meta[
        "sha"
    ]
    c = Counter()
    c["starts"] += 1
    if text is None:
        c["absent"] += 1
        return c
    c["name_guard"] += "__name__" in text
    c["uses_sys"] += "sys." in text
    if not meta["valid"]:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                compile(text, "<inspection>", "exec", dont_inherit=True)
            except (ValueError, TypeError, SyntaxError, OverflowError):
                c["compile_rejected"] += 1
            else:
                c["restricted_only"] += 1
    return c


def audit(ledger, root):
    answers = {
        r["id"]: r for r in rows(root / "answers.jsonl") if r["method"] == "range"
    }
    retries = (
        {r["id"]: r["text"] for r in rows(root / "second.jsonl")}
        if (root / "second.jsonl").exists()
        else {}
    )
    info = {k: Counter() for k in ("range", "search", "rewrite", "retry")}
    changes = Counter()
    moves = Counter()
    for r, t, c in zip(
        ledger, rows(root / "tasks.jsonl"), rows(root / "chosen.jsonl"), strict=True
    ):
        key = r["id"]
        assert key == c["id"] == t["id"]
        meta = r["meta"]
        for k in info:
            if k in meta:
                text = retries[key] if k == "retry" else c["picks"][k]
                info[k].update(inspect(text, meta[k]))
        assert answers[key]["answer_sha"] == r["calls"]["range"]["answer_sha"]
        span = parse(answers[key]["text"])
        if span:
            n = span.stop - span.start
            moves["zero_width_hint"] += n == 0
            moves["empty_replacement"] += not span.lines
        result = meta["placed"]
        if not meta["range"]["green"] and result["green"]:
            width = n + result["hi"] - result["lo"]
            assert width >= 0
            label = "zero" if not width else "nonempty"
            moves[label + "_visible"] += 1
            moves[label + "_joint"] += result["pack"] and result["blind"]
        if not meta["rewrite"]["green"]:
            try:
                same = ast.dump(ast.parse(t["source"])) == ast.dump(
                    ast.parse(c["picks"]["rewrite"])
                )
            except (TypeError, ValueError, SyntaxError, RecursionError):
                same = False
            which = (
                "unchanged"
                if same
                else ("altered" if meta["rewrite"]["valid"] else "invalid")
            )
            changes[which + "_failed"] += 1
            local = r["local"]["rewrite"]
            changes[which + "_local_green"] += local["n"] > 0
            changes[which + "_local_joint"] += (
                local["n"] > 0 and local["pack"] and local["blind"]
            )
    return {"ranges": moves, "language": info, "tree": changes}


if __name__ == "__main__":
    print(
        json.dumps(
            audit(rows(Path(sys.argv[1])), Path(sys.argv[2])), indent=2, sort_keys=True
        )
    )
