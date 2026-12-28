"""Render a self-contained explorer from pinned measurements. No client required."""

import base64
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VIEWER = ROOT / "viewer"
sys.path[:0] = [str(ROOT), str(ROOT / "editions")]
from plan import CASES

import tables as t

SCENARIOS = dict(
    phantom="Pass with no passing version",
    split="Read a mix of two versions",
    old_pass="Pass before a regression",
    old_fail="Fail before a correction",
    late_pass="Read after a correction",
    late_fail="Read after a regression",
    old_equal="Same total, earlier inputs",
    late_equal="Same total, current inputs",
    middle="Read during a temporary change",
    restored="Read before a restoration",
    delayed="Edit after the check finishes",
    unrelated="Edit a memo",
    unknown="Missing input evidence",
    **{"pass": "Unchanged pass", "fail": "Unchanged failure"},
)


def calculate():
    d = t.catalog()
    t.verify(d)
    assert set(SCENARIOS) == set(CASES)
    scores = t.edition_score.reduce(t.rows("editions"))
    cases = {}
    for k, title in SCENARIOS.items():
        q = CASES[k]
        cells = [v for v in t.rows("editions") if v["case"] == k]
        assert len(cells) == 3
        cases[k] = dict(
            title=title,
            states=q.states(),
            a=q.first,
            b=q.second,
            last=q.release if q.release is not None else len(q.edits),
            trust=q.trust,
            n=len(cells),
            result=cells[0]["exit"],
        )
    main = {}
    for panel in t.PANELS:
        main[panel] = {}
        for mode in ("notices", "strict"):
            f = d["cycles"][mode][panel]
            p = t.screens(d, panel, mode)
            main[panel][mode] = dict(
                scope=t.subset(f["scope"], "n ms capped generated fresh sessions"),
                closed=f["exact"].get("closed", 0),
                returned=f["exact"]["returns"],
                corrections={
                    k: t.subset(f.get(k, {}), " ".join(t.COSTS)) for k in t.TAGS
                },
                flags={
                    k: t.subset(p.get(k, {}), " ".join(t.COSTS))
                    for k in t.LOSS
                    if mode == "notices"
                    or k not in {"minus", "exact_joint", "exact_joint_react"}
                },
            )
    test = {}
    for arm in t.ARMS:
        test[arm] = {}
        for tag in t.PAIRS:
            f = d["long-test"][arm]["panels"][tag]
            y = d["landmark"][arm][tag]["counts"]
            deltas = t.subset(
                f, "delta_look delta_write delta_check delta_other delta_uninvoked"
            )
            assert (
                f["total"] == f["after"] - f["before"]
                and sum(deltas.values()) == f["after"]
                and y["all"]["before"] + y["all"]["tail"] == f["after"]
            )
            test[arm][tag] = (
                t.subset(f, "pairs projects a_pass b_pass before after total")
                | deltas
                | dict(
                    pre=y["all"]["before"],
                    tail=y["all"]["tail"],
                    marked=y["marked"]["n"],
                    gap=y["marked"]["gap"],
                )
            )
    alarm = d["stalls"]["reserved"]["deadlines"]["first"]
    results = {}
    for name in t.TRIALS:
        results[name] = [
            dict(
                rule=r["rule"],
                side=r.get("side", r.get("query")),
                n=r.get("lines", r.get("n")),
                case=r["case"],
                exit=r["exit"],
                correct=r["matched"],
                complete=r["complete"],
                ref=r["reference"],
                bytes=r["output"],
            )
            for r in t.rows(name)
        ]
    reviews = {}
    for k, p in d["prepare"].items():
        reviews[k] = dict(
            scope=p["scope"],
            rules={
                rule: {
                    **t.subset(a["counts"], "useful issued discarded"),
                    "twice": a["lead"].get("median_twice"),
                    "overlap": {
                        str(delay): [a["lead"].get(f"benefit_{delay}", 0)]
                        + [
                            a["lead"].get(f"lag_{lag}_{delay}", 0)
                            for lag in (25, 100, 250)
                        ]
                        for delay in (100, 250, 500, 1000)
                    },
                }
                for rule, a in p["policies"].items()
                if rule in t.LABELS
            },
        )
    field = {
        k: dict(
            n=v["all"]["n"],
            passes=v["zero"]["n"],
            over=v["overlap_zero"]["n"],
            **t.subset(v["scope"], "reports post open_report"),
        )
        for k, v in d["exposure"].items()
    }
    return dict(
        delivery=t.delivery.compact(d),
        two=dict(
            labels=t.score_pairs.LABELS,
            archive=d["concurrency"]["reserved"],
            records=[
                r | dict(arm=t.score_pairs.key(r)) for r in t.score_pairs.members()
            ],
        ),
        cases=cases,
        scores=scores,
        rules=t.edition_score.LABELS,
        panels=t.PANELS,
        main=main,
        tags=t.TAGS,
        loss=t.LOSS,
        arms=t.ARMS,
        pairs=t.PAIRS,
        test=test,
        alarms={k: t.subset(v, "hits wrong lead_ms") for k, v in alarm.items()},
        sleep={
            x: {
                k: t.subset(
                    v,
                    "hit_n hit_covered hit_covered_adjusted known_lead known_remaining hit_uncovered",
                )
                for k, v in q.items()
            }
            for x, q in d["sleep"]["reserved"].items()
        },
        review=reviews,
        labels=t.LABELS,
        trials=results,
        suites=t.TRIALS,
        methods=t.METHODS,
        field=field,
    )


def render():
    doc = (VIEWER / "page.html").read_text()
    css = (VIEWER / "style.css").read_text()
    data = json.dumps(
        calculate(), separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).replace("<", r"\u003c")
    script = (
        '"use strict";\nconst D = ' + data + ";\n" + (VIEWER / "app.js").read_text()
    )

    def hash_content(data):
        return base64.b64encode(hashlib.sha256(data.encode()).digest()).decode()

    assert "</script" not in script.lower() and "</style" not in css.lower()
    for key, s in (
        ("SCRIPT_HASH", hash_content(script)),
        ("STYLE_HASH", hash_content(css)),
        # WebKit screenshots in Playwright briefly insert this empty rule.
        ("SYNC_HASH", hash_content("body {}")),
        ("STYLE", css),
        ("SCRIPT", script),
    ):
        assert doc.count("@@" + key + "@@") == 1
        doc = doc.replace("@@" + key + "@@", s)
    return doc


if __name__ == "__main__":
    sys.stdout.buffer.write(render().encode())
