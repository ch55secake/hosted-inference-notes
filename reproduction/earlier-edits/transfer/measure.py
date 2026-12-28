"""Offline analysis. Never emit record-level data, logged commands or answers."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alarms import assess, make, train
from roster import guard
from run import run


def analyse(base, fold, models=None):
    reference, records = run(base, fold, make)
    if models is None:
        assert fold == "dev"
        models = train(records)
    assessments = assess(records, models)
    for arm in ("opus", "sol"):
        gate = assessments[arm]["alarms"]["oracle"]
        d = reference[arm]
        assert (
            gate["gain"]
            == d["released"]["checkpoint_gain"]
            <= d["released"]["complete_later"]
        )
        assert (
            gate["alarm"]
            == d["released"]["checkpoint_early"]
            <= d["released"]["complete_early"]
        )
        assert gate["available"] == d["released"]["eligible"]
        assert gate["calls"] + d["scope"]["unsupported_n"] == d["scope"]["calls"]
        expected = (6, 293) if (arm, fold) == ("opus", "test") else (0, 0)
        assert (d["scope"]["unsupported"], d["scope"]["unsupported_n"]) == expected
        assert d["scope"]["calls"] == d["scope"]["returns"] + d["scope"]["attempts"]
        assert d["scope"]["attempts"] == reference["panel"]["included"] * 3
    return {"reference": reference, "assessment": assessments}, models


def main():
    guard()
    args = sys.argv[1:]
    if len(args) == 2 and args[1] == "dev":
        d, m = analyse(Path(args[0]), "dev")
        out = {"models": m, "dev": d}
    elif len(args) == 3 and args[1] == "test":
        m = json.loads(Path(args[2]).read_bytes())
        d, _ = analyse(Path(args[0]), "test", m)
        out = d
    elif len(args) == 1:
        d, m = analyse(Path(args[0]), "dev")
        t, _ = analyse(Path(args[0]), "test", m)
        out = {"dev": d, "test": t}
    else:
        raise ValueError("Specify the directory containing the two data files")
    print(json.dumps(out, sort_keys=True, indent=1, allow_nan=False))


if __name__ == "__main__":
    main()
