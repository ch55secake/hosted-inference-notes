"""Recompute the measured delivery schedule. No client, server or database."""

import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from frames import CASES, WITH_TOOL, C, F, stimulus
from observer import Hint


def signals(k):
    h = Hint()
    events = [
        (i, s)
        for i, rows in enumerate(stimulus(k, 1))
        for e in rows
        if (s := h.feed(e))
    ]
    return events, h.close(k not in WITH_TOOL)


def review(rows):
    assert len(rows) == 66
    totals = Counter()
    groups = {}
    for n in range(0, len(rows), 2):
        left, right = rows[n : n + 2]
        i = n // 2
        b, m = divmod(i, 11)
        k = list(CASES)[(m + 3 * b) % 10] if m < 10 else "early"
        assert left["on"] != right["on"]
        name = k if m < 10 else "fast"
        z = groups.setdefault(
            name,
            dict(
                n=0,
                stored=left["stored"],
                forward=left["forward"],
                preview=[],
                output=[],
                remaining=[],
                notice=[],
                closed=0,
                retracted=0,
            ),
        )
        for rank, row in enumerate([left, right]):
            assert row["block"] == b and row["kind"] == k and row["slow"] == (m < 10)
            assert (
                row["position"] == rank
                and row["on"] == bool((m + b + rank) % 2)
                and row["paired"]
            )
            assert (
                row["requests"] == 2 + int(k in WITH_TOOL)
                and row["tools"] == row["requests"] - 1
            )
            assert row["stop"] == (k not in WITH_TOOL)
            assert (
                len(row["sent"]) == 5
                and row["sent"] == sorted(row["sent"])
                and row["sent"][0] == 0
            )
            opening, ending = CASES[k]
            stored = {F: 1, C: 2, None: 0}[ending or opening]
            assert row["cli_phase"] == 0 and row["stored"] == stored == z["stored"]
            assert row["forward"] == z["forward"] == (stored if k in WITH_TOOL else -1)
            assert row["points"] == ([-1, -1, -1, stored] if m < 10 else [])
            assert row["cli"] >= row["sent"][3] and row["step"] >= max(
                row["cli"], row["sent"][4]
            )
            events, finish = signals(k) if row["on"] else ([], None)
            assert [(stage, event) for stage, event, _ in row["signals"]] == events
            assert row["close"] == finish
            totals.update(
                clients=1,
                requests=row["requests"],
                tools=row["tools"],
                controls=not row["on"],
                late_record=m < 10,
                forwarded=row["forward"] >= 0,
                unlabeled=stored == 0,
                cli_label=row["cli_phase"] > 0,
            )
            if not row["on"]:
                continue
            z["n"] += 1
            z["closed"] += finish == "confirmed"
            totals["confirmed"] += finish == "confirmed"
            for stage, event, t in row["signals"]:
                assert t >= row["sent"][stage] and (
                    stage == 4 or t <= row["sent"][stage + 1]
                )
                totals[event] += 1
                if event == "withdraw":
                    z["retracted"] += 1
                else:
                    z["preview"].append(stage)
                    z["output"].append(row["cli"] - t)
                    z["remaining"].append(row["sent"][2] - t)
                    z["notice"].append(row["step"] - t)
    for z in groups.values():
        assert z["n"] == 3
        assert len(set(z["preview"])) <= 1
        for f in ("output", "remaining", "notice"):
            v = z[f]
            z[f] = [min(v), median(v), max(v)] if v else []
        z["preview"] = z["preview"][0] if z["preview"] else 0
    return dict(totals=dict(totals), cases=groups)


def report(path=HERE / "calls.jsonl"):
    return review([json.loads(row) for row in path.read_bytes().splitlines()])


if __name__ == "__main__":
    print(
        json.dumps(
            report(Path(sys.argv[1])) if sys.argv[1:] else report(),
            sort_keys=True,
            indent=1,
        )
    )
