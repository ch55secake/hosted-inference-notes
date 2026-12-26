"""Post hoc check of the 1,351 simulated editor views with real SDK calls.

A trusted caller supplies the pinned (patched or pristine) SDK checkout and
the verified historical-study input folder. Nothing in the historical records
is executed or used to address a live file. Each temporary path is ours.
"""

import json
import os
import sys
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

from codec import compact, expand
from render import VERSION, table
from translate_view import bind

LEDGER = "4be93e28dcc2fdd9b7d0b898700e0818b1d7170628e7ffa22b00b7e9cab6fff4"
STUDY = Path(__file__).resolve().parent.parent / "research-toolrounds"
sys.path.insert(0, str(STUDY))
from lineview import show


def audit(mode, sdk, data):
    version = "before" if mode == "translate" else mode
    assert version in VERSION
    os.environ["OPENHANDS_SUPPRESS_BANNER"] = "1"
    sys.path[:0] = [
        str(sdk.resolve() / package) for package in ("openhands-tools", "openhands-sdk")
    ]
    from openhands.tools.file_editor import editor
    from openhands.tools.file_editor.utils.constants import (
        TEXT_FILE_CONTENT_TRUNCATED_NOTICE as note,
    )

    assert Path(editor.__file__).resolve().is_relative_to(sdk.resolve())
    assert sha256(Path(editor.__file__).read_bytes()).hexdigest() == VERSION[version]
    assert len(note) == 250 and "\n" not in note
    records = (data / "matches-all.jsonl").read_bytes()
    assert sha256(records).hexdigest() == LEDGER
    expected = json.loads((STUDY / "snapshots.json").read_bytes())
    hashes = sha256()
    stats = Counter()
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "inert.txt"
        for raw in records.splitlines():
            r = json.loads(raw)
            if r["split"] != "test":
                continue
            key = r["key"]
            original = (data / "source" / key).read_bytes()
            assert sha256(original).hexdigest() == expected[key]
            s = original.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
            source = table(s)
            assert len(s) == r["size"] and len(source) == r["n"]
            path = r["requested"]  # use only as a description
            ed = editor.FileEditor()
            response = ed._make_output(s, path)
            header = "Here's the result of running `cat -n` on " + path + ":\n"
            assert response.startswith(header)
            body = response[len(header) :]
            stats["views"] += 1
            stats["body_chars"] += len(body)
            stats["max_chars"] = max(stats["max_chars"], len(response))
            stats["over_50000"] += len(response) > 50000
            hashes.update(sha256(response.encode()).digest())
            cut = s[:7875] + note + s[-7875:]
            if version == "before":
                assert body == "".join(
                    f"{n:6}\t{v}\n" for n, v in enumerate(table(cut), 1)
                )
            else:
                assert body == show(s, wire_notice=note)
                packed = compact(response, path=path, clipped=True)
                assert packed == header + show(s, wire_notice=note, compact=True)
                assert expand(packed, path=path, clipped=True) == response
                stats["max_compact_chars"] = max(
                    stats["max_compact_chars"], len(packed)
                )
                stats["compact_over_50000"] += len(packed) > 50000
                stats["compact_body_chars"] += len(packed) - len(header)
            # The visible file path in this view points only at an isolated copy.
            file.write_text(s, encoding="utf-8")
            actual = ed(command="view", path=str(file))
            assert not actual.is_error and actual.text.partition("\n")[2] == body
            if mode == "translate":
                binding = {"path": str(file), "revision": expected[key], "request": key}
                mapped = bind(actual.text, snippet=s, **binding)
                assert mapped.join is not None
                try:
                    mapped.resolve(mapped.join, **binding)
                except ValueError:
                    stats["joins_rejected"] += 1
                else:
                    raise AssertionError("A clipped row cannot have an address")
            seam = 1 + s[:7875].count("\n")
            last = 1 + s[:-7875].count("\n")
            assert last >= seam
            target = None
            for j, row in enumerate(table(body), 1):
                label, _, text = row.partition("\t")
                if j == seam:
                    continue
                true = j if j < seam else last + j - seam
                assert source[true - 1] == text
                n = int(label)
                if mode == "translate":
                    n = mapped.resolve(n, **binding)
                    assert n == true
                stats["complete"] += 1
                stats["correct"] += n == true
                if true > last and last > seam and text.strip():
                    target = true, n
            if target is None:
                continue
            true, n = target
            marker = "# verification marker"
            while marker in source:
                marker += "!"
            inserted = ed(
                command="insert", path=str(file), insert_line=n, new_str=marker
            )
            assert not inserted.is_error
            result = table(file.read_text(encoding="utf-8"))
            target_rows = source.copy()
            target_rows.insert(true, marker)
            assert (result == target_rows) == (true == n)
            assert result[n] == marker
            stats["probes"] += 1
            stats["landed"] += result == target_rows
    assert (
        stats["views"] == 1351
        and stats["probes"] == 1347
        and stats["complete"] == 583449
    )
    return {
        "renderer": mode,
        "display_sha256": hashes.hexdigest(),
        "counts": dict(stats),
    }


if __name__ == "__main__":
    out = audit(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
    Path(sys.argv[4]).write_text(json.dumps(out, sort_keys=True, indent=2) + "\n")
    print(out)
