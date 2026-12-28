"""Verify schedules and compute the two-check comparisons from numeric rows."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from required import Required
from schedules import long_plan, short_plan

RESULTS = HERE.parent / "results"
LABELS = dict(
    serial="Caelum · serial",
    default="Caelum · defaults",
    wide="Caelum · 150 s",
    short="Caelum · 0.5 s",
    async_="Caelum · background",
    native="OpenCode · 0.5 s",
)


def key(r):
    if r["client"] == "native":
        return "native"
    return r["mode"] if r["mode"] != "async" else "async_"


def members():
    return [json.loads(x) for x in (RESULTS / "pairs.jsonl").read_bytes().splitlines()]


def verify_record(r):
    a = r["coverage"]
    assert len(a) == r["requests"] and a[:2] == [0, 0]
    assert sorted(a) == a and set(a) <= {0, 1, 2}
    assert 0 < r["first_return_us"] <= r["task_us"] <= r["total_us"]
    assert r["task_bytes"] > 0 and r["titles"] == 1 and r["host_exit"] == 0
    assert r["notices"] >= 0
    expected = (1 - r["slow_exit"], r["slow_exit"])
    required = Required(["unit", "pack"])
    for i, name in enumerate(("unit", "pack")):
        result = r["receipts"][i]
        assert result == "running" or (type(result) is int and result == expected[i])
        if result == "running":
            required.record(name, dict(status="running", shellID=name))
        else:
            required.record(name, dict(exit=result))
        start = r["starts_us"][i]
        end = r["ends_us"][i]
        actual = r["exits"][i]
        if start is None:
            assert end is None and actual is None and result == "running"
        else:
            assert 0 <= start <= r["total_us"]
        if end is not None:
            assert start <= end <= r["total_us"] and actual == expected[i]
        if actual is None:
            assert result == "running"
        else:
            assert type(actual) is int and actual == expected[i]
        if result != "running":
            assert end is not None
    assert (required.state == "waiting") == ("running" in r["receipts"])
    if None not in r["starts_us"]:
        length = min(t if t is not None else r["total_us"] for t in r["ends_us"]) - max(
            r["starts_us"]
        )
        assert abs(length - r["overlap_us"]) <= 1
    else:
        assert r["overlap_us"] is None
    if r["shown"]:
        assert a[-1] == 2 and list(expected) == r["exits"] and not r["wrong"]
    assert not (r["wrong"] and r["shown"])


def validate(data, rows):
    for panel, x in data["concurrency"].items():
        scope = data["cycles"]["notices"][panel]["scope"]
        f = x["steps"]
        assert all(f[k] == scope[k] for k in ("ms", "n", "sessions"))
        assert f["stops"] == data["reports"][panel]["reports"]["n"]
        assert x["running"]["done"] == data["reports"][panel]["checks"]["n"]
        assert x["running"]["after_stop"] == data["reports"][panel]["checks"]["after"]
        assert (
            f["adjacent"] <= f["adjacent_any"]
            and f["overlapping"]
            <= f["clocked"]
            <= f["two_exit"]
            <= f["multiple"]
            <= f["check"]
            <= f["n"]
        )
        for k in ("multiple", "two_exit", "two_running", "overlapping", "adjacent"):
            assert x.get(k, {}).get("n", 0) == f[k]
        for k in ("n", "done", "after_stop", "failed", "near", "pending_at_stop"):
            assert x["running"][k] == x["explicit_running"].get(k, 0) + x[
                "absent_running"
            ].get(k, 0)
        for k in ("absent_running", "explicit_running"):
            a = x[k]
            assert a["n"] == x["receipts"][k] == a["default"] + a["configured"]
            assert a["near"] == a["near_default"] + a["near_configured"] <= a["n"]
            assert a["failed"] <= a["done"] <= a["notice"] <= a["n"]
    assert len(rows) == 52
    for r, schedule in zip(rows, [*short_plan(), *long_plan()], strict=True):
        assert (
            tuple(r[k] for k in ("mode", "slow_exit", "hold", "reverse", "client"))
            == schedule
        )
        verify_record(r)


def groups(rows):
    d = defaultdict(list)
    for x in rows:
        d[key(x)].append(x)
    return d


def stats(group):
    u = group

    def total(k):
        return sum(x[k] for x in u)

    return dict(
        n=len(u),
        correct=total("shown"),
        wrong=total("wrong"),
        titles=total("titles"),
        ambiguous=sum("running" in x["receipts"] for x in u),
        pending=sum(None in x["exits"] for x in u),
        overlap=sum((x["overlap_us"] or 0) > 0 for x in u),
        requests=total("requests"),
        bytes=total("task_bytes"),
        ms=median(x["total_us"] for x in u) / 1000,
        observed=sum(x["coverage"][-1] == 2 for x in u),
    )


def paired(rows):
    vs = groups(rows)
    diffs = []
    proportional = []
    for a, b in zip(vs["serial"], vs["default"], strict=True):
        assert a["reverse"] == b["reverse"] and a["slow_exit"] == b["slow_exit"]
        diffs.append(a["total_us"] - b["total_us"])
        proportional.append(diffs[-1] / a["total_us"])
    return dict(
        n=len(diffs),
        earlier=sum(x > 0 for x in diffs),
        ms=median(diffs) / 1000,
        range_ms=[min(diffs) / 1000, max(diffs) / 1000],
        median_fraction=median(proportional),
    )


def summary(rows):
    return {
        title: {k: stats(v) for k, v in groups(section).items()}
        for title, section in (("short", rows[:48]), ("long", rows[48:]))
    } | dict(pairs=paired(rows[:48]))


def render(d, out, labels, table):
    items = members()
    validate(d, items)
    tally = summary(items)
    out.extend(
        [
            "## Two required checks",
            "",
            "A scripted receiver can report both named outcomes only after both status markers arrive. Every run has one failing test. A running receipt means that at least one tool returned a job instead of a final status. A later notice can still supply that status. Observed overlap counts positive intersections of the instrumented runner intervals, censored at command exit.",
            "",
        ]
    )
    for key_, title in [
        ("short", "250 ms and 1.2 s holds"),
        ("long", "250 ms and 124 s holds"),
    ]:
        out.extend(["### " + title, ""])
        table(
            out,
            [
                "Client and policy",
                "Runs",
                "Observed overlap",
                "Running receipt",
                "Both seen",
                "Correct pair",
                "Task calls",
                "Titles",
                "Median command ms",
            ],
            [
                [
                    LABELS[k],
                    q["n"],
                    q["overlap"],
                    q["ambiguous"],
                    q["observed"],
                    q["correct"],
                    q["requests"],
                    q["titles"],
                    f"{q['ms']:,.1f}",
                ]
                for k, q in tally[key_].items()
            ],
        )
    a = tally["pairs"]
    out.extend(
        [
            f"The paired default commands returned earlier than serial commands in {a['earlier']} of {a['n']} short comparisons. The median paired difference was {a['ms']:.1f} ms. Across pairs the median fractional reduction was {a['median_fraction']:.1%}. The holds, fixture and replies were controlled. Time to an incomplete acknowledgement cannot count as a speed improvement.",
            "",
        ]
    )
    table(
        out,
        [
            "Session group",
            "Decisions",
            "Multiple checks",
            "Multiple exits",
            "Overlap",
            "Adjacent sole checks",
            "Running without flag",
            "Near wait",
            "Matched notice",
        ],
        [
            [
                labels[p],
                q["steps"]["n"],
                q["steps"]["multiple"],
                q["steps"]["two_exit"],
                q["steps"]["overlapping"],
                q["steps"]["adjacent"],
                q["absent_running"]["n"],
                q["absent_running"]["near"],
                q["absent_running"]["done"],
            ]
            for p, q in d["concurrency"].items()
        ],
    )
    out.extend(
        [
            "The last two columns describe checks returned as running with the background field omitted. Near means within one second of the supplied timeout or 120 seconds when absent. It does not establish the cause of the return. A matching notice must identify the same shell and give a completed status with an integer exit inside the observed stretch.",
            "",
        ]
    )


if __name__ == "__main__":
    rows = members()
    validate(
        {
            k: json.loads((RESULTS / (k + ".json")).read_bytes())
            for k in ("concurrency", "cycles", "reports")
        },
        rows,
    )
    print(json.dumps(summary(rows), indent=1, sort_keys=True))
