# /// script
# requires-python = ">=3.12"
# dependencies = ["unidiff==0.7.5", "duckdb==2.0.1"]
# ///
"""Check each issue's gold rows using the independent unidiff parser."""

import json
import re
import sys
from pathlib import Path

from unidiff import PatchSet

from handles import HERE, lines, render
from select_cases import load_inputs


def check(root, manifest):
    files = json.loads(manifest.read_text())["files"]
    records, snapshots, tasks = load_inputs(root)
    del records, snapshots
    n = 0
    for r in files:
        patch = tasks[r["issue"]][1].replace("\r\n", "\n").strip("\n") + "\n"
        path = r["path"]
        header = "diff --git a/" + path + " b/" + path + "\n"
        (part,) = [
            s for s in re.split(r"(?m)(?=^diff --git )", patch) if s.startswith(header)
        ]
        (change,) = PatchSet(part.splitlines(keepends=True))
        assert change.source_file == "a/" + path
        assert change.target_file == "b/" + path
        s = (root / "source" / r["key"]).read_text(encoding="utf-8")
        src = lines(s)
        old = []
        for h in change:
            for line in h:
                if line.is_removed or line.is_context:
                    i = line.source_line_no
                    assert src[i - 1] == line.value.removesuffix("\n")
                    if line.is_removed and src[i - 1].strip():
                        old.append(i)
        assert old == r["changed"]
        addresses = set(render(path, s, "absolute").addresses)
        assert sorted(set(old) & addresses) == r["visible"]
        n += len(r["visible"])
    print(len(files), "issues and", n, "visible locations independently verified")


if __name__ == "__main__":
    check(Path(sys.argv[1]), HERE / "membership.json")
