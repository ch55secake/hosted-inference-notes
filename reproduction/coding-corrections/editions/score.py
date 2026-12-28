"""Validate the isolated client records against the independent schedule table."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from plan import CASES, plan

LABELS = dict(
    raw="Apply every exit",
    none="Withhold all",
    project="No edit",
    inputs="No relevant edit",
    same="Equal inputs at both ends",
    issued="Compare at output",
    receipt="Compare at delivery",
)


def reduce(rows):
    tables = defaultdict(Counter)
    for q, (block, key) in zip(rows, plan(), strict=True):
        assert q["block"] == block and q["case"] == key
        case = CASES[key]
        x = case.oracle()
        y = x["current"]
        assert (q["edits"], q["exit"], q["reference"], q["equal"]) == (
            len(case.edits),
            x["status"],
            x["reference"],
            y,
        )
        assert (q["launch_equal"], q["release_equal"]) == (x["same"], x["issued"])
        assert q["unchanged"] is True and q["requests"] >= 3 and q["tools"] >= 4
        expect = "unknown" if not case.trust else "current" if y else "different"
        assert q["relation"] == expect
        err = q["exit"] != q["reference"]
        tables["scope"].update(
            n=1,
            current=y,
            disagree=err,
            false_pass=err and q["exit"] == 0,
            split=x["transient"],
            unknown=not case.trust,
            label_bytes=q["label_bytes"],
            requests=q["requests"],
            tools=q["tools"],
        )
        for name, accept in (
            ("raw", True),
            ("none", False),
            ("project", x["project"]),
            ("inputs", x["inputs"]),
            ("same", x["same"]),
            ("issued", x["issued"] and case.trust),
            ("receipt", q["relation"] == "current"),
        ):
            tables[name].update(
                current=accept and y,
                different=accept and not y,
                refused_current=not accept and y,
                refused_other=not accept and not y,
                wrong=accept and err,
                false_pass=accept and err and q["exit"] == 0,
            )
    for name in LABELS:
        z = tables[name]
        sc = tables["scope"]
        assert z["current"] + z["refused_current"] == sc["current"]
        assert z["different"] + z["refused_other"] == sc["n"] - sc["current"]
    return dict(tables)


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) > 1:
        raise SystemExit("Supply at most one measured file")
    path = Path(args[0]) if args else HERE.parent / "results/editions.jsonl"
    print(
        json.dumps(
            reduce(map(json.loads, path.read_bytes().splitlines())),
            sort_keys=True,
            indent=1,
        )
    )
