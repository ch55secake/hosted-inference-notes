"""Probe the longest identical displaced run with the actual OpenHands editor.

The only edited files are temporary, inert copies. No source is run.
"""

import argparse
import json
import os
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from neighbors import HERE, PINS, encode, summary, table
from render import VERSION
from translate_view import bind


def evaluate(mode, checkout, archive):
    version = "before" if mode == "translate" else mode
    os.environ["OPENHANDS_SUPPRESS_BANNER"] = "1"
    sys.path[:0] = [
        str(checkout.resolve() / s) for s in ("openhands-tools", "openhands-sdk")
    ]
    from openhands.tools.file_editor import editor

    assert Path(editor.__file__).resolve().is_relative_to(checkout.resolve())
    assert sha256(Path(editor.__file__).read_bytes()).hexdigest() == VERSION[version]
    ledger = list(map(json.loads, (HERE / "neighbors.jsonl").read_bytes().splitlines()))
    longest = summary(ledger)["longest"]
    key = longest["key"]
    data = (archive / "source" / key).read_bytes()
    expected = json.loads(PINS.read_bytes())[key]
    assert sha256(data).hexdigest() == expected
    source = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    assert encode(source, key) in ledger
    full = table(source)
    begin = longest["source"]
    n = longest["width"]
    first = longest["label"]
    middle = (n - 1) // 2
    goal = begin + middle
    intended = full[begin - 1 : begin - 1 + n]
    assert intended == full[first - 1 : first - 1 + n] and full[goal - 1].strip()
    assert (
        full[begin - 2] != full[first - 2]
        and full[begin - 1 + n] != full[first - 1 + n]
    )
    result = {
        "mode": mode,
        "key": key,
        "version_sha": VERSION[version],
        "target": goal,
        "expected_first": begin,
        "range_size": n,
    }
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "inert.txt"
        path.write_text(source)
        ed = editor.FileEditor()

        def action(command, **args):
            r = ed(command=command, path=str(path), **args)
            assert not r.is_error
            return r.text

        display = action("view")
        shown = table(display)[1:]
        segment = shown[first - 1 : first - 1 + n]
        label = begin if mode == "after" else first
        assert segment == [f"{i:6}\t{text}" for i, text in enumerate(intended, label)]
        at = label
        if mode == "translate":
            meta = {"path": str(path), "revision": expected, "request": "longest"}
            bound = bind(display, snippet=source, **meta)
            translated = [bound.resolve(v, **meta) for v in range(label, label + n)]
            assert translated == list(range(begin, begin + n))
            at = translated[0]
        reread = table(action("view", view_range=[at, at + n - 1]))[1:]
        assert reread == [f"{i:6}\t{text}" for i, text in enumerate(intended, at)]
        target = at + middle
        mark = "# controlled insertion"
        assert mark not in full
        action("insert", insert_line=target, new_str=mark)
        edited = table(path.read_text())
        assert edited[target] == mark
        assert edited[:target] + edited[target + 1 :] == full
        intended_edit = full.copy()
        intended_edit.insert(goal, mark)
        reached = edited == intended_edit
        assert reached == (mode != "before")
        result.update(
            first_displayed=label,
            first_reread=at,
            same_text_lines=n,
            inserted_after=target,
            observed_displacement=target - goal,
            landed=reached,
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("before", "after", "translate"))
    p.add_argument("checkout", type=Path)
    p.add_argument("archive", type=Path)
    args = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    print(
        json.dumps(
            evaluate(args.mode, args.checkout, args.archive), sort_keys=True, indent=2
        )
    )
