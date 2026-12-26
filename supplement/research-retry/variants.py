"""Test a ranked list or syntax-tree edits in the same restricted worker."""

import ast
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "research-splice"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "research-mechanisms"))
from decoder import edits
from judge import code_hash, lab, visible


def spellings(rule, source):
    if rule == "token":
        if not isinstance(source, list) or len(source) > 192:
            raise ValueError("Wrong token list")
        yield from source
    elif rule == "tree":
        if not source or not lab.build(source):
            return
        tree = ast.parse(source)
        if len(list(ast.walk(tree))) > 600:
            return
        for _, _, candidate in itertools.islice(edits(tree), 192):
            try:
                text = ast.unparse(candidate)
            except (ValueError, RecursionError):
                text = None
            yield text
    else:
        raise ValueError("Unknown scoring rule")


def select(task, rule, source):
    if task.get("entry") or len(task["examples"]) != 4:
        raise ValueError("Outside the fixed study")
    check = visible(task)
    seen = set()
    stats = {"examined": 0, "runs": 0, "picked": None, "sha": None, "aborted": False}
    found = None
    try:
        for i, text in enumerate(spellings(rule, source)):
            if lab.COUNTS["local_timeout"] >= 3:
                break
            stats["examined"] += 1
            if not text or text in seen:
                continue
            seen.add(text)
            obj = lab.build(text)
            if obj is None:
                continue
            stats["runs"] += 1
            if lab.timed(0.025, check, obj, default=False, phase="local"):
                stats.update(picked=i + 1, sha=code_hash(text))
                found = text
                break
    except lab.Expired:
        found = None
        stats.update(picked=None, sha=None, aborted=True)
        lab.COUNTS["local_timeout"] += 1
    stats["timeouts"] = lab.COUNTS["local_timeout"]
    return found, stats


if __name__ == "__main__":
    lab.seal()
    item, method, variants = json.load(sys.stdin)
    print(json.dumps(select(item, method, variants)))
