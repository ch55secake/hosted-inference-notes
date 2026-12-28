"""Check cross-file identities and regenerate the tabular summary in RESULTS.md."""

import json
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "outcomes"
ARMS = {"opus": "Opus 5.5", "sol": "GPT-6.1 Sol"}
EXTERNAL = {
    "sonnet_56": "Sonnet 5.6",
    "opus_56": "Opus 5.6",
    "astra_63": "GPT-6.3 Astra",
}
POLICIES = {
    "native": "Native tools, no prose",
    "native_text": "Native tools, allowing prose",
    "inspect": "Narrow shell, no prose",
    "inspect_text": "Narrow shell, allowing prose",
    "syntax": "Longer syntax screen",
    "tracked": "Gaps with tracked state",
    "spaced": "Gaps without the state filter",
    "unresolved": "Allow unclassified shell",
    "any_shell": "Any successful shell or native lookup",
}
GATES = {
    "at1": "Inspection 1",
    "at2": "Inspection 2",
    "at4": "Inspection 4",
    "time25": "Position at 0.25",
    "time50": "Position at 0.50",
    "time75": "Position at 0.75",
    "full25": "Full at 0.25",
    "full50": "Full at 0.50",
    "full75": "Full at 0.75",
    "oracle": "Perfect foresight",
}
SCENES = {
    "direct_500": "Source first, 500 ms",
    "direct_100": "Source first, 100 ms",
    "direct_0": "Source first, 0 ms",
    "reverse_500": "Source last, 500 ms",
}


def get(k):
    return json.loads((SOURCE / (k + ".json")).read_bytes())


def fixed(x, d=2):
    return format(
        Decimal(str(x)).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP), "f"
    )


def pc(x, total=1000000, d=2):
    return fixed(Decimal(x) * 100 / total, d) + "%"


def checked():
    runs = {
        n: get(n)
        for n in [
            "field",
            "broader",
            "input_clocks",
            "external",
            "comparison",
            "development",
            "paired",
            "order",
            "transfer_pairs",
            "audit",
            "timing",
            "repeat_timing",
        ]
    }
    f, b, g = [runs[k] for k in ("field", "broader", "input_clocks")]
    for split, data in f.items():
        w = b[split]
        clocks = g[split]
        z = Counter(data["scope"])
        for k in ("n", "ms", "in", "out", "missing"):
            assert z[k] == w["scope"][k]
        assert clocks["scope"]["patches"] == z["patches"]
        for label in ("native", "native_text", "inspect", "inspect_text", "any_shell"):
            d = Counter(data[label])
            assert d["n"] == d["all_steps"] - d["sequences"]
            assert d["advance"] == d["ms"] + d["post"]
            assert d["extra_instant"] == d["fast"] - d["advance"]
            assert d["post"] <= d["concurrent"] <= d["advance"] <= d["fast"]
            assert d["fast"] <= d["tail"] + d["ms"]
            assert d["concurrent"] == d["double_count"] + d["post"]
            assert d["loose_allowance"] <= z["ms"]
        for k in ("all", "inspect", "syntax", "unresolved", "tracked", "spaced"):
            a = Counter(w[k])
            assert a["n"] == a["all_steps"] - a["sequences"]
            assert a["net_out"] == a["out"] - a["branch_out"]
        for k in ("linked", "stable", "immediate"):
            h = Counter(clocks[k])
            assert h["pairs"] == h["known"] + h["unknown"]
            assert h["post"] <= h["ready"] <= h["early"] <= h["tail"] <= h["ms"]
            assert h["gain"] == h["early"] - h["ready"] <= h["argument"]
            assert h["after_gain"] == h["early"] - h["post"]
        assert clocks["stable"].get("gain", 0) <= clocks["wide"].get("gain", 0)
    for book in (f, b, g):
        for key, row in book["reserved"].items():
            for metric, v in row.items():
                if metric.startswith("max_") or metric.endswith(("_ppm", "projects")):
                    continue
                assert (
                    sum(
                        book[split].get(key, {}).get(metric, 0)
                        for split in ("later", "other")
                    )
                    == v
                ), (key, metric)
    for d in runs["external"].values():
        c = Counter(d)
        assert (
            c["edit_n"]
            <= c["some_n"]
            <= c["any_n"]
            <= c["suffix"]
            <= c["has_next"]
            <= c["eligible"]
        )
        for k in ("edit", "some", "any", "write", "mutation"):
            assert c[k + "_all"] == c[k + "_n"] + c[k + "_groups"]
    for name, fold in [("development", "dev"), ("comparison", "test")]:
        ref = runs[name]["reference"]
        assessment = runs[name]["assessment"]
        for model in ARMS:
            m = ref[model]
            c = Counter(m["scope"])
            z = runs["paired"][fold][model]["scope"]
            assert c["calls"] == z["calls"] and c["solved"] == z["solved"]
            assert c["attempts"] == 3 * ref["panel"]["included"] == z["n"]
            assert c["parsed"] + c["unsupported"] == c["attempts"]
            assert c["returns"] + c["attempts"] == c["calls"]
            y = m["released"]
            assert y["complete_early"] <= y["complete"] <= y["eligible"]
            assert (
                y["checkpoint_gain"]
                <= y["complete_later"]
                <= y["later"]
                <= m["stop_probable"]["later"]
            )
            o = assessment[model]["alarms"]["oracle"]
            assert c["calls"] == o["calls"] + c["unsupported_n"]
            assert (
                o["alarm"] == y["checkpoint_early"]
                and o["gain"] == y["checkpoint_gain"]
            )
            if name == "comparison":
                a = runs["audit"][model]
                for field, metric in [
                    ("n", "eligible"),
                    ("complete", "complete"),
                    ("early", "complete_early"),
                    ("later", "complete_later"),
                    ("alarm", "checkpoint_early"),
                    ("gain", "checkpoint_gain"),
                ]:
                    assert a["primary_" + field] == y[metric]
                    assert a["different_" + field] <= a["primary_" + field]
        for policy in GATES:
            pool = Counter(assessment["pooled"]["alarms"][policy])
            separate = Counter()
            for model in ARMS:
                separate.update(assessment[model]["alarms"][policy])
            assert pool == separate
            assert pool["alarm"] == pool["known"] + pool["unknown"]
            assert (
                pool["useful"]
                <= pool["hit"]
                <= pool["known"]
                <= pool["alarm"]
                <= pool["active"]
                <= pool["total"]
            )
            assert (
                pool["promote"]
                == pool["duplicate"] + pool["hit"]
                == pool["gain"] - pool["alarm"] + pool["hit"]
            )
    assert (
        sum(
            runs[k]["reference"]["panel"]["included"]
            for k in ("development", "comparison")
        )
        == 202
    )
    return runs


def followups():
    def read(name):
        return json.loads((ROOT / (name + ".json")).read_bytes())

    return dict(
        candidates={k: read("preview/" + k) for k in ("dev", "test")},
        versions=read("preview/host"),
        stops=read("phase/extra"),
        phases=read("phase/decisions"),
        deliveries=read("phase/results"),
    )


def latest_tables(add):
    d = followups()
    add("## 87 · How early was the submitted patch visible?")
    add(
        "The comparison contains 864 attempts. Submission identity and evaluation can be assessed on 777. The same candidate can match a passing or failing submission. Available calls count later nonterminal decisions and do not imply any eliminated inference."
    )
    rows = []
    for k, label in (
        ("first", "First group"),
        ("two", "Two distinct"),
        ("all", "All distinct"),
        ("merged", "Latest by path"),
        ("repeat", "First repeat"),
        ("whole", "Complete outputs"),
    ):
        x = d["candidates"]["test"]["both"][k]
        rows.append(
            (
                label,
                x["jobs"],
                x["known_jobs"],
                x["hit"],
                x["pass_hit"],
                x["lead"],
                x["pass_lead"],
                x["extra"],
            )
        )
    add(
        table(
            (
                "Rule",
                "Jobs",
                "Assessed jobs",
                "Matches",
                "Passing",
                "With lead",
                "Passing with lead",
                "Available calls",
            ),
            rows,
        )
    )
    x = d["candidates"]["test"]["both"]
    f = x["files"]
    add(
        f"Among {f['standard']} submitted patches in the text grammar, every section of {f['all_seen']} was available in the recognised displays. Taking the latest section per path reconstructed {x['merged']['hit']}. Just {f['seen_new']} of {f['new_files']} new file sections appeared verbatim. [Independent replay](preview/README.md)."
    )
    rows = []
    for k, label in (
        ("patch", "First patch"),
        ("one", "One stable step"),
        ("two", "Two"),
        ("three", "Three"),
        ("five", "Five"),
        ("check", "Successful check"),
        ("review", "Git review"),
    ):
        x = d["versions"]["reserved"]["strict"][k]
        rows.append(
            (
                label,
                x["notices"],
                x["stable"],
                x["changed"] + x.get("reverted", 0),
                x["interrupt"],
                x["prior_ten"],
                f"{x['before']['p50'] / 1000:.3f}",
            )
        )
    add("### Tracked revisions in 45 engineering sessions")
    add(
        table(
            (
                "First notice",
                "Notices",
                "Still current",
                "Changed",
                "Interrupted",
                "≥10 s before reply",
                "Median s before reply",
            ),
            rows,
        )
    )
    add(
        "Stability requires identical observed endpoints through a normal report. Median times use only stable, timed outcomes. They exclude the last decision. A matching snapshot does not certify the correctness of a repair."
    )
    add("## 88 · Can a client distinguish commentary from an answer?")
    rows = []
    for k, label in (
        ("dev", "Development"),
        ("reserved", "Comparison"),
        ("new", "Later additions"),
        ("mixed", "Mixed roots, Astra only"),
        ("child", "Child sessions"),
    ):
        x = d["stops"][k]
        rows.append(
            (
                label,
                x["scope"]["calls"],
                x["scope"]["reports"],
                x["text"]["false"],
                x["phase"]["hit"],
                x["scan"]["hit"],
                x["scan"]["false"],
            )
        )
    add(
        table(
            (
                "Records",
                "Decisions",
                "Reports",
                "Text false alarms",
                "First phase hits",
                "Scan hits",
                "Scan false alarms",
            ),
            rows,
        )
    )
    add(
        "Reading successive text labels before the first tool was a follow-up to the comparison misses. The last two groups were scored separately after fixing that rule. The extra alert occurred in a decision with a recorded error. A phase is a provisional hint. The host still determines completion."
    )
    rows = []
    for k in (
        "early",
        "late",
        "first_only",
        "absent",
        "comment",
        "revision",
        "promotion",
        "transition",
        "with_tool",
        "false_end",
        "fast",
    ):
        x = d["deliveries"]["cases"][k]
        rows.append(
            (
                k,
                {0: "None", 1: "Text", 3: "Item end"}[x["preview"]],
                {0: "Absent", 1: "Final", 2: "Comment"}[x["stored"]],
                x["closed"],
                x["retracted"],
                f"{x['output'][1] / 1000:.3f}" if x["output"] else "—",
            )
        )
    add("### Scripted local Responses streams")
    add(
        table(
            (
                "Condition",
                "Preview at",
                "Stored field",
                "Confirmed",
                "Withdrawn",
                "Median ms to CLI text",
            ),
            rows,
        )
    )
    add(
        "Three matched pairs per condition. Each trial retained the native patch, title and terminal reply. Paced inputs introduced waits before and after text. Only the fast condition has no scheduled wait. CLI text is the completed JSON text part. [Event definitions and observer](phase/README.md)."
    )


def table(headers, rows):
    lines = [headers, ("---",) + ("---:",) * (len(headers) - 1)]
    lines.extend(rows)
    assert all(len(r) == len(headers) for r in lines)
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in lines)


def report():
    v = checked()
    parts = [
        "# Earlier edits in numbers",
        "Generated by [report.py](report.py). Use the [interactive explorer](explore.html) to change assumptions. Positive differences favour the earlier schedule or label. The studies use different denominators.",
    ]
    add = parts.append
    data = v["field"]["reserved"]
    broad = v["broader"]["reserved"]
    z = data["scope"]
    add("## 82 · How much work precedes an edit?")
    add(
        f"The comparison contains {z['n']:,} decisions in {z['sessions']} sessions, {z['ms'] / 1000:,.3f} seconds of recorded decision time and {z['out']:,} generated tokens. Keep the first inspection. Columns count later positions. The last column subtracts the recorded edit output once per qualifying sequence as a proxy for one duplicate proposal."
    )
    rows = []
    for k, label in POLICIES.items():
        d = data[k] if k in data else broad[k]
        rows.append(
            (
                label,
                d["long"],
                d["n"],
                pc(d["ms"], z["ms"]),
                pc(d["out"], z["out"]),
                f"{d['out'] - d['branch_out']:+,}",
            )
        )
    add(
        table(
            ("Screen", "Sequences ≥2", "Later", "Time", "Generated", "Net tokens"), rows
        )
    )
    add(
        "The broadest rule includes verification, mutations and opaque commands. These are overlapping descriptive screens. None establishes that a decision could safely be deleted."
    )
    rows = []
    for k, label in EXTERNAL.items():
        d = Counter(v["external"][k + "_all"])
        rows.append(
            (
                label,
                d["attempts"],
                f"{d['n']:,}",
                d["suffix"],
                d["edit_n"],
                d["some_n"],
                d["mutation_n"],
            )
        )
    add(
        table(
            (
                "Terminal-Bench",
                "Attempts",
                "Decisions",
                "Any successor",
                "All updates",
                "Any update",
                "Mutation",
            ),
            rows,
        )
    )
    add(
        "These are later positions in uninterrupted runs before the indicated successor. Outcomes of the requested updates are unknown."
    )
    add("## 83 · Was a passing alternative visible?")
    r = v["comparison"]["reference"]
    tot = Counter()
    rows = []
    for k, label in ARMS.items():
        a = r[k]
        d = a["released"]
        c = Counter(a["scope"])
        later = a["stop_probable"]["later"]
        tot.update(
            calls=c["calls"],
            later=later,
            eligible=d["later"],
            credit=d["complete_later"],
            excluded=c["unsupported_n"],
        )
        rows.append(
            (
                label,
                c["calls"],
                later,
                d["later"],
                d["complete"],
                d["complete_later"],
                d["checkpoint_gain"],
            )
        )
    add(
        table(
            (
                "Longtail-SWE",
                "Calls",
                "Later inspections",
                "With alternative",
                "Matches",
                "Later after match",
                "After inspection",
            ),
            rows,
        )
    )
    extra = tot["credit"] + tot["excluded"] + tot["later"] - tot["eligible"]
    add(
        f"The screen finds {tot['credit']} of {tot['calls']:,} calls ({pc(tot['credit'], tot['calls'])}). Crediting every inspection without an eligible alternative plus all excluded calls gives {extra:,} ({pc(extra, tot['calls'])}). This sensitivity still requires the specified evidence where measurable."
    )
    rows = []
    for k, label in GATES.items():
        c = Counter(v["comparison"]["assessment"]["pooled"]["alarms"][k])
        rows.append(
            (
                label,
                *(
                    c[m]
                    for m in (
                        "alarm",
                        "unknown",
                        "hit",
                        "useful",
                        "gain",
                        "duplicate",
                        "promote",
                    )
                ),
            )
        )
    add(
        table(
            (
                "Policy",
                "Fired",
                "Unknown",
                "Match",
                "Work left at match",
                "Later calls",
                "Duplicate",
                "Promote",
            ),
            rows,
        )
    )
    add(
        "Duplicate charges one additional call per alarm. Promote credits each match with replacing a call. Neither assumes observed repairs from the proposed policy. Perfect foresight uses future information."
    )
    add("## 84 · Is an earlier first write cheaper?")
    rows = []
    for k, label in ARMS.items():
        d = v["paired"]["test"][k]
        for key, pair in [("primary", "0 / 1"), ("left", "0 / 2"), ("right", "1 / 2")]:
            a = d[key]
            c = a["counts"]
            p = a["change_ppm"]
            rows.append(
                (
                    label + " · " + pair,
                    c["pairs"],
                    c["pre_gap"],
                    c["a_rest"] - c["b_rest"],
                    str(c["a_pass"]) + " / " + str(c["b_pass"]),
                    pc(p["calls"]),
                    pc(p["out"]),
                    pc(p["ms"]),
                )
            )
    add(
        table(
            (
                "Model · indices",
                "Pairs",
                "Fewer before",
                "Extra from write",
                "Passes",
                "Calls",
                "Output",
                "Time",
            ),
            rows,
        )
    )
    add(
        "Passes show earlier / later labels. Percentage columns compare work per recorded success, including the cost of failures. Neither group was assigned a treatment."
    )
    rows = []
    for k, label in ARMS.items():
        x = v["order"][k]
        p = x["placebo"]
        rows.append(
            (
                label,
                p["pairs"],
                pc(p["median_ppm"]),
                pc(p["range_ppm"][0]),
                pc(p["range_ppm"][1]),
                pc(x["all"]["change_ppm"]["calls"]),
            )
        )
    add(
        table(
            (
                "Unchanged runs",
                "Pairs incl. ties",
                "Random median",
                "2.5th",
                "97.5th",
                "Actual, all pairs",
            ),
            rows,
        )
    )
    add(
        "The first three percentages assign random positions to unchanged runs. The last uses observed first writes and weights each issue equally."
    )
    add(
        table(
            ("Terminal-Bench", "Pairs 0 / 1", "Pairs 2 / 3", "All eligible pairs"),
            [
                (
                    label,
                    *(
                        pc(v["transfer_pairs"][k][t]["change_ppm"]["calls"])
                        for t in ("first", "second", "all")
                    ),
                )
                for k, label in EXTERNAL.items()
            ],
        )
    )
    add(
        "These comparisons use main decisions per recorded success. The last column averages eligible pairs within each task."
    )
    add("## 85 · Can the checker start during the edit?")
    add(
        "Source first makes the necessary file available in the first stream fragment. Compare with starting when the final fragment arrives. Medians use within-block differences. Percentages divide summed differences by the summed baseline times."
    )
    rows = []
    for lib in ("minimal", "default"):
        for case, label in SCENES.items():
            for n, series in enumerate(("timing", "repeat_timing"), 1):
                cell = v[series]["cells"][lib + "_" + case]
                g = cell["gain"]
                x = g["interval_us"]
                rows.append(
                    (
                        lib.capitalize() + " · " + label,
                        n,
                        cell["n"],
                        x["positive"],
                        fixed(x["median"] / 1000, 3),
                        pc(x["ppm"]),
                        pc(g["process_us"]["ppm"]),
                    )
                )
    add(
        table(
            (
                "Libraries · schedule",
                "Run",
                "Pairs",
                "Faster",
                "Median ms",
                "Interval",
                "Process",
            ),
            rows,
        )
    )
    scopes = Counter()
    for k in ("timing", "repeat_timing"):
        scopes.update(v[k]["scope"])
    add(
        f"Across {scopes['sessions']} client runs, {scopes['reports']} checks returned a matching verdict and {scopes['refused']} refused edits returned no report. The {scopes['jobs']} checker jobs include {scopes['discarded']} discarded results. All provider responses were scripted locally."
    )
    c = v["input_clocks"]["reserved"]
    p = c["stable"]
    add(
        f"In a different protocol retaining later verification, {p['positive']} of {c['scope']['multi']} multi-file patches had positive incremental overlap in the stable comparison. The favourable timing model gives {p['gain'] / 1000:.3f} s ({pc(p['gain'], z['ms'], 3)} of all recorded decision time)."
    )
    add("## 86 · Does earlier checking still help with an incremental compiler?")
    extra = json.loads((ROOT / "reuse/outcomes/results.json").read_bytes())
    rows = []
    for version in ("6.0.3", "local", "7.0.2", "7.1.2", "7.2.0-dev.20261217.1"):
        for method in ("inplace", "relocated") if version == "7.1.2" else ("inplace",):
            q = [
                Counter(extra["matrix"]["_".join((version, method, form))])
                for form in ("global", "module")
            ]
            name = "7.0.2 installed" if version == "local" else version
            name += " · copied" if method == "relocated" else " · in place"
            rows.append(
                (
                    name,
                    *(str(x["equal"]) + " / " + str(x["n"]) for x in q),
                    *(
                        sum(x[k] for x in q)
                        for k in ("missed", "retained", "changed_error")
                    ),
                )
            )
    add(
        table(
            (
                "Compiler",
                "Scripts",
                "Modules",
                "False pass",
                "Old failure",
                "Wrong error",
            ),
            rows,
        )
    )
    add(
        "The two agreement columns compare status and diagnostic bytes. Each 72-case cell covers 36 state transitions twice, with different libraries. Eight-case cells are narrower controls. All timing measurements below use 7.1.2."
    )
    rows = []
    scopes = [("global", "Scripts"), ("module", "Modules")]
    for form, name in scopes:
        for lib in ("minimal", "default"):
            x = extra["service"][form + "_" + lib]
            rows.append(
                (
                    name + " · " + lib,
                    *(
                        fixed(x["median_us"][k] / 1000, 3)
                        for k in ("seed", "fresh", "empty", "ready")
                    ),
                    pc(x["reuse"]["ppm"]),
                    pc(x["first"]["ppm"]),
                )
            )
    add(
        table(
            (
                "Service · ms",
                "Initial",
                "Full",
                "Empty",
                "Primed",
                "Reuse",
                "First use",
            ),
            rows,
        )
    )
    add(
        "Each time is the median over 12 blocks. Savings compare total primed time with total full time. First use also charges the pre-edit build. Empty creates incremental state for the edited files without an earlier build."
    )
    rows = []
    for form, name in scopes:
        for lib in ("minimal", "default"):
            for case, label in SCENES.items():
                cell = extra["client"]["cells"]["_".join((form, lib, case))]
                q = cell["early_ready"]["interval_us"]
                rows.append(
                    (
                        name + " · " + lib,
                        label,
                        cell["blocks"],
                        q["wins"],
                        fixed(q["median"] / 1000, 3),
                        pc(q["ppm"]),
                        pc(cell["early_ready"]["process_us"]["ppm"]),
                        pc(cell["early_fresh"]["interval_us"]["ppm"]),
                    )
                )
    add(
        table(
            (
                "Setting",
                "Order and gap",
                "Pairs",
                "Faster",
                "Median ms",
                "Primed",
                "Process",
                "Full",
            ),
            rows,
        )
    )
    add(
        "Primed and Full compare earlier checks with starting at the final argument within each compiler setting. Process includes startup and exit with priming. Median milliseconds and faster-pair counts refer to the primed comparison."
    )
    s = extra["client"]["scope"]
    add(
        f"Across {s['sessions']} clients, {s['reports']} accepted edits received a matching verdict and {s['refused']} rejected edits received none. All {s['jobs']} compiler jobs agreed with independent references, including {s['discarded']} discarded results. [Reproduction and setup costs](reuse/README.md)."
    )
    latest_tables(add)
    add(
        "See [Evidence and limits](EVIDENCE.md) for coverage and [the papers](../../pdf/earlier-edits.pdf) for definitions. Codex assisted with research, analysis and writing."
    )
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    print(report(), end="")
