"""Offline numerical checks and the human-readable tables. Python 3.11+."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
sys.path.insert(0, str(ROOT / "editions"))
import score as edition_score

sys.path.insert(0, str(ROOT / "returns"))
import report as delivery
import score_pairs

TERMINAL = dict(
    astra_63="Codex · GPT-6.3 Astra",
    opus_56="Claude Code · Opus 5.6",
    sonnet_56="Claude Code · Sonnet 5.6",
)


def read(name):
    return json.loads((RESULTS / (name + ".json")).read_bytes())


def rows(name):
    return [
        json.loads(k) for k in (RESULTS / (name + ".jsonl")).read_bytes().splitlines()
    ]


def pct(x, y):
    return f"{100 * x / y:.2f}%" if y else "—"


def asnum(x):
    return f"{int(x):,}"


def subset(q, keys):
    return {k: q.get(k, 0) for k in keys.split()}


COSTS = "n ms capped generated fresh".split()
PANELS = dict(
    reserved="Comparison",
    later="Later",
    other="Other projects",
    dev="Development",
    mixed="Mixed roots",
    new="New",
)
TAGS = dict(
    exact_closed="Identical input",
    exact_after="After the result",
    exact_repeat="Repeated failure",
    command_closed="Command and directory",
    wide_closed="Wider grammar",
    exact_loose="Any check passes",
    shell_closed="All shell commands",
    exact_tail="Entire remaining run",
)
LOSS = dict(
    back="Returns to a version",
    clean_back="Clean patch changes",
    exact="All visible replies repeated",
    stable_native_silent="Repeated native, stable and silent",
    all_error="Every tool errored",
    flat="Patch with equal endpoints",
    empty="No text or tool",
    inclusive="Union of broad flags",
    combined="Union with exact corrections",
    minus="Reversals and repeats outside other flags",
    exact_joint="Residual plus exact corrections",
    exact_joint_react="Residual plus positions after the result",
)
METHODS = dict(
    direct="Direct",
    plain="Plain pipeline",
    pipefail="Pipefail",
    drain="Full drain and pipefail",
    view="Capped reader",
    separate="Separate statuses",
)
ARMS = dict(opus="Claude Opus 5.5", sol="GPT-6.1 Sol")
PAIRS = dict(primary="0 / 1", left="0 / 2", right="1 / 2")
LABELS = dict(
    edit="On the edit",
    token="First token",
    blank="Text row",
    phase="Final label",
    wait250="Wait 250 ms",
    hybrid250="250 ms or label",
    hybrid500="500 ms or label",
    hybrid1000="1 s or label",
    hybrid2000="2 s or label",
)
TRIALS = dict(
    checks="Generated diagnostic",
    framework="Python unittest",
    filtered="Filtered unittest",
)


def catalog():
    return {p.stem: read(p.stem) for p in sorted(RESULTS.glob("*.json"))}


def screens(d, panel, mode):
    z = d["progress"][mode][panel].copy()
    if mode == "notices":
        z["minus"] = d["incidents"][panel].get("minus", {})
        for k in ("exact_joint", "exact_joint_react"):
            z[k] = d["versions"][panel].get(k, {})
    return z


def verify(d):
    delivery.verify(d)
    score_pairs.validate(d, score_pairs.members())
    c = d["cycles"]
    p = d["progress"]
    assert set(PANELS) == set(c["notices"]) == set(p["strict"])
    assert c["original"] == p["original"]
    for panel in PANELS:
        split = c["notices"][panel]
        sc = split["scope"]
        for mode in ("strict", "notices"):
            a = c[mode][panel]
            b = p[mode][panel]
            assert a["scope"] == b["scope"]
            for k in COSTS:
                assert a["scope"][k] == sc[k]
            for kind in ("exact", "command", "wide", "shell"):
                r = a[kind]
                assert r["returns"] == r["zero"] + r["nz"]
                assert (
                    r.get("closed", 0) + r.get("no_edit", 0)
                    == r.get("observed_pass", 0)
                    <= r.get("opened", 0)
                    <= r["nz"]
                )
                for key in COSTS:

                    def f(what):
                        return a.get(kind + "_" + what, {}).get(key, 0)

                    assert (
                        f("repair") <= f("after") <= f("closed") <= f("tail") <= sc[key]
                    )
            for key in COSTS:
                assert a.get("exact_closed", {}).get(key, 0) == b.get("cycle", {}).get(
                    key, 0
                )

                def part(tag):
                    return b.get(tag, {}).get(key, 0)

                assert (
                    part("clean_back")
                    <= part("back")
                    <= part("inclusive")
                    <= part("combined")
                    <= part("outer_combined")
                    <= sc[key]
                )
                assert (
                    part("inclusive")
                    <= part("combined")
                    <= part("inclusive") + part("cycle")
                )
        z = d["incidents"][panel]
        for x, y in (("empty", "empty"), ("bad", "bad_patch"), ("flat", "flat")):
            for k in COSTS:
                assert z.get(x, {}).get(k, 0) == p["notices"][panel].get(y, {}).get(
                    k, 0
                )
        v = d["versions"][panel]
        for kind in ("exact", "command", "wide", "shell"):
            assert v[kind].get("closed", 0) == split[kind].get("closed", 0)
            for before, after in (("retrieved", "closed"), ("react", "after")):
                for k in COSTS:
                    assert v.get(kind + "_" + before, {}).get(k, 0) == split.get(
                        kind + "_" + after, {}
                    ).get(k, 0)
        for k in COSTS:
            x = z["minus"].get(k, 0)
            joint = v.get("exact_joint", {}).get(k, 0)
            assert x <= v.get("exact_joint_react", {}).get(k, 0) <= joint
            assert joint == x + v.get("exact_retrieved", {}).get(k, 0) - v.get(
                "exact_common", {}
            ).get(k, 0)
        field = d["exposure"][panel]
        scope = field["scope"]
        assert scope["n"] == sc["n"]
        assert field["all"]["n"] == split["audit"]["matched_check"]
        assert (
            scope["last_report"]
            <= scope["open_report"]
            <= scope["post"]
            <= scope["reports"]
        )
        for key in (
            "n",
            "cross",
            "pass_exit",
            "actions",
            "patches",
            "earlier",
            "report",
            "later",
        ):
            for tag, pre in (("all", ""), ("overlap", "overlap_")):
                assert field.get(tag, {}).get(key, 0) == sum(
                    field.get(pre + t, {}).get(key, 0) for t in ("zero", "nonzero")
                )
        assert field["zero"]["cross"] == field["overlap_zero"]["n"]
        assert scope["post"] == field["overlap_zero"]["reports"]
        s = d["stalls"][panel]
        q = s["counts"]["scope"]
        assert (q["calls"], q["timed"], q["ms"], q["generated"]) == (
            sc["n"],
            sc["timed"],
            sc["ms"],
            sc["generated"],
        )
        assert q["ms"] == q["pre"] + q["stream"] + q["post"]
        for family, series in s["deadlines"].items():
            x = sorted(series, key=int)
            for col in ("hits", "wrong", "warnings", "lead_ms"):
                a = [series[k].get(col, 0) for k in x]
                assert a == sorted(a, reverse=True)
        al = s["deadlines"]["first"]["300"]
        for mode in ("short", "extended"):
            vals = d["sleep"][panel][mode]
            for t, v in vals.items():
                assert v["timed"] == sc["timed"] and v["total_ms"] == sc["ms"]
                assert v.get("hit_lead", 0) == al.get("lead_ms", 0)
                assert (
                    v.get("hit_n", 0) == al["hits"]
                    and v.get("other_n", 0) == al["wrong"]
                )
                assert v.get("hit_covered", 0) + v.get("hit_uncovered", 0) == al["hits"]
                assert v.get("hit_covered_adjusted", 0) <= v.get("hit_adjusted", 0)
                assert v.get("hit_exclusion", 0) + v.get(
                    "hit_awake_remaining", 0
                ) == al.get("lead_ms", 0)
            a = [vals[str(t)].get("hit_remaining", 0) for t in (-2000, 0, 2000)]
            assert a == sorted(a, reverse=True)
        rs = d["restarts"]["frames"][panel]
        for r in rs.values():
            assert r["all"]["n"] == sc["timed"] and r["all"]["alarm"] == al["warnings"]
            assert (
                r.get("dark_two", {}).get("n", 0)
                <= r.get("dark_retry", {}).get("n", 0)
                <= r.get("dark", {}).get("n", 0)
            )
        assert d["field"][panel]["calls"] == sc["n"]
        if panel not in d["answer"]:
            continue
        q = d["answer"][panel]["counts"]
        w = d["prepare"][panel]
        assert sc["n"] == q["scope"]["n"]
        assert q["eager"]["issued"] == w["scope"]["versions"]
        for z in w["policies"].values():
            counts = z["counts"]
            lead = z["lead"]
            u = counts.get("useful", 0)
            assert u == lead.get("n", 0) <= w["scope"]["reports"]
            assert (
                u + counts.get("discarded", 0)
                == counts.get("issued", 0)
                <= w["scope"]["versions"]
            )
            for delay in (100, 250, 500, 1000):
                t = [lead.get("benefit_" + str(delay), 0)] + [
                    lead.get(f"lag_{lag}_{delay}", 0) for lag in (25, 100, 250)
                ]
                assert t == sorted(t, reverse=True) and t[0] <= u * delay
    for tag in ("all", "zero", "overlap_zero", "overlap_nonzero", "scope"):
        for col in (
            "n",
            "cross",
            "pass_exit",
            "reports",
            "open_report",
            "post",
            "last_report",
        ):

            def count(p):
                return d["exposure"][p].get(tag, {}).get(col, 0)

            assert count("reserved") == count("later") + count("other")
    second = d["confirmation"]
    first = d["sleep"]["reserved"]["short"]["0"]
    for k in (
        "timed",
        "covered",
        "hit_n",
        "hit_covered",
        "hit_asleep",
        "known_lead",
        "known_remaining",
        "hit_covered_adjusted",
    ):
        assert first[k] == second["unfiltered"][k]
    assert second["matched"] == second["agreement"]["match"]
    for g in second["corroborated"].values():
        assert g["hits"] == g["unknown"] + g["covered"] == first["hit_n"]
        assert g["covered"] == g["asleep"] == first["hit_covered"]
        assert g["raw_lead_ms"] == first["known_lead"]
        assert g["eligible"] == g["active_lead_ms"] == 0 and g["longest_ms"] <= 300000
    assert (
        second["corroborated"]["0"]["longest_ms"]
        <= second["corroborated"]["2000"]["longest_ms"]
    )
    edition_score.reduce(rows("editions"))
    assert sum(len(rows(k)) for k in (*TRIALS, "live", "barrier", "editions")) == 317
    for fold in ("dev", "test"):
        for arm, v in d["long-" + fold].items():
            x = d["diagnostics"][fold][arm]
            assert x["trials"] + x.get("structural", 0) == v["scope"]["attempts"]
            assert x["calls"] == v["scope"]["slots"]
            assert x["recognised_adverse_ok"] == v["scope"]["all_hidden"]
    for panel in (
        *d["field"].values(),
        *d["terminal"].values(),
        *(z for w in d["diagnostics"].values() for z in w.values()),
    ):
        for tag in ("n", "adverse_ok", "ok"):

            def value(kind):
                return panel.get(kind + "_" + tag, 0)

            assert value("test") + value("strict") - value("both") == value("either")
            assert (
                value("prefix") + value("suffix") == value("single") <= value("strict")
            )
            assert value("search") <= value("mentioned") <= value("either")


def trial_counts(name, order="all", side="any", size="all", case="any"):
    records = rows(name)
    out = {}
    for rule in METHODS:
        x = [
            q
            for q in records
            if q["rule"] == rule
            and (case == "any" or q["case"] == case)
            and (order == "all" or q["block"] == int(order))
            and (
                side == "any"
                or q.get("side", q.get("query"))
                in (side, "all" if name == "framework" else side)
            )
            and (size == "all" or q.get("lines", q.get("n")) == int(size))
        ]
        if not x:
            continue
        c = Counter()
        for q in x:
            c.update(
                n=1,
                complete=q["complete"],
                exit_ok=q["exit"] == q["reference"],
                matched=q["matched"],
                body=q["output"],
                input=q["input"],
                received=q.get("delta_bytes", 0),
                zero_wrong=q["reference"] != 0 and q["exit"] == 0,
                interrupted=not q["complete"],
            )
        if name == "framework":
            c.update(median_us=median(q["us"] for q in x))
        out[rule] = dict(c)
    return out


def table(out, head, seq):
    def line(values):
        assert len(head) == len(values)
        return "| " + " | ".join(str(t) for t in values) + " |"

    out.extend([line(head), line(["---"] + ["---:"] * (len(head) - 1))])
    out.extend(line(r) for r in seq)
    out.append("")


def render():
    d = catalog()
    verify(d)
    out = [
        "# Coding corrections in numbers",
        "",
        "[Research guide](README.md) · [Evidence](EVIDENCE.md) · [Interactive explorer](explore.html) · [Volume](../../pdf/coding-corrections.pdf)",
        "",
        "All percentages use the displayed frame. The clock sums cover decisions and can include overlap or machine sleep. A measured share of prior work is not a prediction of savings. Different screens can describe the same step.",
        "",
        "## 89 · Calls after the first apparent write",
        "",
        "Each row compares the attempt writing earlier with the one writing later on the same issue. Counts are signed totals. The first apparent write belongs to the second segment. The last column counts only later nonterminal positions after a recognised adverse check, with zero positions on unmarked attempts.",
        "",
    ]
    seq = []
    for arm in ARMS:
        for label in PAIRS:
            v = d["long-test"][arm]["panels"][label]
            s = d["landmark"][arm][label]["counts"]
            seq.append(
                [
                    ARMS[arm],
                    PAIRS[label],
                    v["pairs"],
                    -v["before"],
                    v["after"],
                    v["total"],
                    s["marked"]["gap"],
                    s["all"]["tail"],
                ]
            )
    table(
        out,
        [
            "Model",
            "Runs",
            "Pairs",
            "Before",
            "From write",
            "Total",
            "Marked pairs alone",
            "After signal",
        ],
        seq,
    )
    out += [
        "The comparison uses 144 issues across 92 repositories. Pairs share runs. Changing the landmark to a reported patch path is a retrospective diagnostic.",
        "",
        "## 90 · Rechecks on the same input",
        "",
        "A window starts at the failing check and ends just before the successful retry. The first edit and the final check remain outside it. The second row in each panel charges only decisions after the failure became observable.",
        "",
    ]
    seq = []
    for mode in ("strict", "notices"):
        f = d["cycles"][mode]["reserved"]
        s = f["scope"]
        for k, title in TAGS.items():
            r = f.get(k, Counter())
            seq.append(
                [
                    mode,
                    title,
                    asnum(r["n"]),
                    f"{r['ms'] / 1000:,.3f}",
                    pct(r["ms"], s["ms"]),
                    pct(r["generated"], s["generated"]),
                    pct(r["fresh"], s["fresh"]),
                ]
            )
    table(
        out,
        [
            "Frame",
            "Window",
            "Decisions",
            "Seconds",
            "Time",
            "Generation",
            "Fresh input",
        ],
        seq,
    )
    out += [
        "The notices frame accepts a completion notice bound to an earlier asynchronous request. The strict frame breaks at every other event. Wider and all-shell rules use the command and working directory. Entire remaining runs need no successful recheck.",
        "",
    ]
    seq = []
    for k, title in PANELS.items():
        f = d["cycles"]["notices"][k]
        m = f["exact"]
        s = f["scope"]
        seq.append(
            [
                title,
                s["sessions"],
                asnum(s["n"]),
                m["returns"],
                m["nz"],
                m.get("opened", 0),
                m.get("closed", 0),
                pct(f.get("exact_closed", {}).get("ms", 0), s["ms"]),
            ]
        )
    table(
        out,
        [
            "Panel",
            "Sessions",
            "Decisions",
            "Check results",
            "Nonzero",
            "After edit",
            "Closed",
            "Time",
        ],
        seq,
    )
    out += [
        "The comparison combines Later and Other projects. Six members of the prior 47-session comparison are missing. Only target-model stretches count in mixed roots.",
        "",
    ]
    f = d["cycles"]["notices"]["reserved"]
    old = d["cycles"]["original"]["reserved"]
    seq = []
    for k, label in (
        ("n", "Decisions"),
        ("ms", "Elapsed ms"),
        ("generated", "Generated tokens"),
        ("fresh", "Fresh input"),
    ):
        total = old[k]
        missing = total - f["scope"][k]
        observed = f["exact_closed"][k]
        seq.append(
            [
                label,
                asnum(total),
                asnum(missing),
                asnum(observed),
                pct(observed, total),
                pct(observed + missing, total),
                pct(total / 10 - observed, missing),
            ]
        )
    table(
        out,
        [
            "Weight",
            "Original",
            "Missing",
            "Observed exact",
            "Lower",
            "Upper",
            "Needed from missing for 10%",
        ],
        seq,
    )
    out += [
        "The bounds allow none or all of the missing mass to be in exact windows. The last column divides the gap to one tenth of the original total by the missing weight. Values above 100% would be infeasible.",
        "",
        "## 91 · Apparent inactivity",
        "",
        "The same 9,545 decisions include 9,537 timed records. The capped clock limits every decision to one minute in both numerator and denominator.",
        "",
    ]
    v = screens(d, "reserved", "notices")
    seq = []
    for k, label in LOSS.items():
        r = Counter(v.get(k, {}))
        seq.append(
            [
                label,
                asnum(r["n"]),
                *[
                    pct(r[u], v["scope"][u])
                    for u in ("ms", "capped", "generated", "fresh")
                ],
            ]
        )
    table(
        out, ["Screen", "Decisions", "Time", "Capped", "Generation", "Fresh input"], seq
    )
    out += [
        "Equal tracked endpoints can conceal real changes. The residual removes empty, all-error and equal-endpoint patch decisions from the broad union. The last two rows add windows to that residual, charging shared positions once. These sets still include potentially useful observations.",
        "",
        "## 92 · A deadline on the stream",
        "",
        "The alarm starts at the first token and stops at dispatch or stream end. All alarms use a strict threshold. The lead is measured to stream end on transport failures.",
        "",
    ]
    v = d["stalls"]["reserved"]
    seq = []
    for t, x in sorted(v["deadlines"]["first"].items(), key=lambda p: int(p[0])):
        seq.append(
            [
                t,
                x["hits"],
                x["wrong"],
                f"{x.get('lead_ms', 0) / 1000:,.3f}",
                pct(x.get("lead_ms", 0), v["counts"]["scope"]["ms"]),
            ]
        )
    table(
        out,
        ["Seconds", "Transport", "Other", "Lead in seconds", "Total time share"],
        seq,
    )
    out += [
        "At 300 seconds the power record brackets 33 of 39 transport alarms. Six are unresolved. The short convention ends a sleep at the first recorded return. The extended convention continues to a full wake. A positive margin expands each exclusion at both ends.",
        "",
    ]
    seq = []
    for mode, z in d["sleep"]["reserved"].items():
        for pad in (-2000, 0, 2000):
            a = z[str(pad)]
            seq.append(
                [
                    mode,
                    pad,
                    a["hit_covered"],
                    a["hit_covered_adjusted"],
                    f"{a['known_remaining'] / 1000:,.3f}",
                    a["hit_uncovered"],
                ]
            )
    table(
        out,
        [
            "Convention",
            "Margin in ms",
            "Covered",
            "Still cross 300 s",
            "Remaining seconds in coverage",
            "Uncovered",
        ],
        seq,
    )
    out += [
        "A repeat extraction of the host history changed some background-wake classifications. Each row uses the same 41 sessions. A start counts only when the last transition was a background wake immediately following sleep.",
        "",
    ]
    seq = []
    for title, a, b in (
        (
            "First",
            d["restarts"]["agreement"],
            d["restarts"]["frames"]["reserved"]["0"]["dark"],
        ),
        (
            "Repeat",
            d["confirmation"]["agreement"],
            d["confirmation"]["starts"]["0"]["dark"],
        ),
    ):
        seq.append(
            [
                title,
                a["recorded"],
                a["match"],
                b["n"],
                b["transport"],
                b["normal"],
                b["held_beyond_stop"],
            ]
        )
    table(
        out,
        [
            "Extraction",
            "Durations",
            "Matched",
            "Starts",
            "Transport",
            "Normal",
            "Normal before full wake",
        ],
        seq,
    )
    out += [
        "On the second extraction we required a unique positive duration agreeing exactly with the first return. The following sensitivity reduces each end of those exclusions. All figures refer to the same covered transport alarms.",
        "",
    ]
    seq = []
    for k, v in d["confirmation"]["corroborated"].items():
        seq.append(
            [
                k,
                v["covered"],
                v["asleep"],
                v["eligible"],
                f"{v['longest_ms'] / 1000:.3f}",
            ]
        )
    table(
        out,
        [
            "Trim per end in ms",
            "Covered",
            "Alarm during sleep",
            "Still eligible",
            "Longest adjusted interval in seconds",
        ],
        seq,
    )
    out += [
        "## 93 · Preserving a check’s outcome",
        "",
        "All 216 client tests are local, scripted and independent of model inference. Correct requires reaching the end and reporting the producer’s exit. Bounded views must also meet their display checks. The direct control requests the whole result once per suite. Each display method has separate head and tail cells in the first two series.",
        "",
    ]
    seq = []
    for run, title in TRIALS.items():
        for k, x in trial_counts(run).items():
            seq.append(
                [
                    title,
                    METHODS[k],
                    x["n"],
                    x["complete"],
                    x["exit_ok"],
                    x["matched"],
                    f"{x['body'] / x['n']:,.1f}",
                ]
            )
    table(
        out,
        [
            "Series",
            "Method",
            "Trials",
            "Finished",
            "Exit agrees",
            "Correct",
            "Mean result bytes",
        ],
        seq,
    )
    out += [
        "The search series uses a literal grep filter. Separate statuses allow an empty search to coexist with a successful check. One completion marker prevents credit for a lucky exit code after early termination.",
        "",
    ]
    seq = []
    for title, z in (
        [(ARMS[k], x) for k, x in d["diagnostics"]["test"].items()]
        + [(TERMINAL[k], x) for k, x in d["terminal"].items()]
        + [("OpenCode comparison", d["field"]["reserved"])]
    ):
        seq.append(
            [
                title,
                *[
                    asnum(z.get(k, 0))
                    for k in "either_n either_adverse_ok mentioned_n search_n single_n single_adverse_ok".split()
                ],
            ]
        )
    table(
        out,
        [
            "Archive",
            "Candidates",
            "Adverse with success",
            "Head or tail mention",
            "After search",
            "Simple shape",
            "Adverse in simple",
        ],
        seq,
    )
    out += [
        "Candidates meet the whole-command or producer screen. A candidate can contain several actions. A diagnostic beside success is a clue and cannot by itself establish a mistaken outcome.",
        "",
        "## 94 · Preparing a review",
        "",
        "The stricter version chain contains 1,170 changes and 83 eligible reports. Times use a stored-row proxy. The last column assumes a 250 ms job with 100 ms notification lag and sums the preparation that could overlap the response.",
        "",
    ]
    seq = []
    for k, title in LABELS.items():
        r = d["prepare"]["reserved"]["policies"][k]
        c = r["counts"]
        x = r["lead"]
        seq.append(
            [
                title,
                c["issued"],
                c["useful"],
                c["discarded"],
                f"{x.get('median_twice', 0) / 2:,.0f}",
                x.get("at_250", 0),
                x.get("lag_100_250", 0),
            ]
        )
    table(
        out,
        [
            "Rule",
            "Started",
            "Kept",
            "Discarded",
            "Median lead in ms",
            "At least 250 ms",
            "Overlap in ms",
        ],
        seq,
    )
    out += [
        "The 20 visibility trials and 18 observer pairs measure a scripted local client. Of 12 paced valid previews all were ready before the stop. Three further paced previews were withdrawn. The three unpaced leads include one late result.",
        "",
        "## 95 · Which version did a background check test?",
        "",
        "A crossing means at least one successful single native patch follows launch and precedes the linked notice. We lack historical read versions and process finish times. The last two columns count reports. A newer pass can be any recognised verification launched after the last intervening edit.",
        "",
    ]
    seq = []
    for k, title in PANELS.items():
        f = d["exposure"][k]
        s = f["scope"]
        seq.append(
            [
                title,
                f["all"]["n"],
                f["zero"]["n"],
                f["overlap_zero"]["n"],
                s["reports"],
                s["post"],
                s["open_report"],
            ]
        )
    table(
        out,
        [
            "Panel",
            "Linked",
            "Passes",
            "Crossing passes",
            "Reports",
            "With crossing pass",
            "No newer pass",
        ],
        seq,
    )
    series = edition_score.reduce(rows("editions"))
    total = series["scope"]
    out += [
        f"The controlled study has {total['n']} jobs in three blocks of 15 schedules. Of these, {total['current']} read the receiving version and {total['n'] - total['current']} read different inputs. Each rule is applied to these same jobs. Wrong means the accepted exit disagrees with the test on the receiving version.",
        "",
    ]
    seq = []
    for k, title in edition_score.LABELS.items():
        a = series[k]
        seq.append(
            [
                title,
                a["current"],
                a["different"],
                a["refused_current"],
                a["wrong"],
                a["false_pass"],
            ]
        )
    table(
        out,
        [
            "Rule",
            "Current accepted",
            "Different accepted",
            "Current withheld",
            "Wrong",
            "False pass",
        ],
        seq,
    )
    out += [
        "A trusted comparison at delivery withheld three current jobs without evidence of complete inputs. The recorded exit stays intact. These constructed schedules test attribution and provide no estimate of the prevalence of stale results.",
        "",
    ]
    delivery.render(d, out, PANELS, table)
    score_pairs.render(d, out, PANELS, table)
    out += [
        "Codex assisted with research, analysis and writing.",
        "",
    ]
    return "\n".join(out)


if __name__ == "__main__":
    sys.stdout.write(render())
