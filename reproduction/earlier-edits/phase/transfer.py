"""Compare text positions on phase-only projections, grouped by source session.

Input is JSONL of decisions with stop, clean and ordered parts. No content,
message identifiers, paths, times, token counts or tool arguments are needed.
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from decisions import first, scan

NAMES = ("all", "text", "phase", "scan", "any")


def project(row):
    if (
        type(row) != dict
        or set(row) != {"stop", "clean", "parts"}
        or type(row["parts"]) is not list
        or type(row["stop"]) is not bool
        or type(row["clean"]) is not bool
    ):
        raise ValueError("projection")
    parts = []
    for code in row["parts"]:
        if code == "tool":
            parts.append(dict(type="tool"))
        elif code in ("commentary", "final_answer", "unknown"):
            parts.append(dict(type="text", text="x", native={"phase": code}))
        else:
            raise ValueError("part")
    tool = "tool" in row["parts"]
    label = row["clean"] and row["stop"] and not tool and bool(parts)
    a = first(parts)
    flags = (
        True,
        bool(a),
        a == "final_answer",
        scan(parts),
        "final_answer" in row["parts"],
    )
    return label, tool, flags


def aggregate(sessions):
    out = {key: Counter() for key in NAMES}
    scope = Counter()
    projects = set()
    for group, rows in sessions:
        projects.add(group)
        scope.update(sessions=1)
        counts = Counter()
        for row in rows:
            label, tool, flags = project(row)
            scope.update(
                calls=1,
                reports=label,
                tools=tool,
                plain=not tool,
                mixed=("commentary" in row["parts"] and "final_answer" in row["parts"]),
            )
            for name, fire in zip(NAMES, flags, strict=True):
                c = out[name]
                c.update(
                    predicted=fire,
                    hit=label and fire,
                    miss=label and not fire,
                    false=fire and not label,
                    later_tool=fire and tool,
                )
                for k, p in (
                    ("alarm", fire),
                    ("wrong", fire != label),
                    ("report", label),
                ):
                    counts[name + "_" + k] += p
        for name in NAMES:
            for k in ("alarm", "wrong", "report"):
                x = counts[name + "_" + k]
                c = out[name]
                c[k + "_sessions"] += x > 0
                c[k + "_maximum"] = max(c[k + "_maximum"], x)
    scope["projects"] = len(projects)
    return dict(scope=scope, **out)


def load(path):
    with path.open("rb") as f:
        for line in f:
            yield json.loads(line)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Pass GROUP=JSONL for each session")
    pairs = [x.split("=", 1) for x in sys.argv[1:]]
    print(
        json.dumps(
            aggregate((k, load(Path(p))) for k, p in pairs), sort_keys=True, indent=1
        )
    )
