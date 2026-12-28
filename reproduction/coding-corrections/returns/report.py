"""Numerical appendix and compact data for the delivery views."""

from score_delivery import field, host_counts, jobs, total, trials

ARMS = dict(
    pending="Caelum · pending",
    foreground="Caelum · foreground",
    early="Caelum · early result",
    native="OpenCode · pending",
)
MARGINS = (0, 100, 1000, 2000)


def verify(data):
    field(data)
    trials()
    host_counts()


def compact(data):
    field = {}
    for name, x in data["builds"].items():
        f = {}
        for tier in ["confirmed", "linked"]:
            passes = x[tier + "_cross_zero"]
            alljobs = x[tier + "_async"]
            f[tier] = dict(
                n=passes["n"],
                all=alljobs["n"],
                thresholds={
                    m: dict(
                        first=passes[f"before_first_{m}"],
                        last=passes[f"before_last_{m}"],
                        after=passes[f"later_than_last_{m}"],
                        message=passes[f"last_message_{m}"],
                        token=passes[f"last_token_{m}"],
                        tool=passes[f"last_tool_{m}"],
                        local=passes[f"last_inside_{m}"],
                        another=alljobs[f"another_{m}"],
                        calls=x.get(f"union_{tier}_all_{m}", {}).get("n", 0),
                    )
                    for m in MARGINS
                },
            )
        r = data["reports"][name]
        field[name] = dict(
            data=f,
            passes=x["join_cross_zero"]["n"],
            reports=r["reports"]["n"],
            resumed=r["reports"]["resumed"],
            matched=r["reports"]["continued"],
            tools=r.get("continuations", {}).get("tools", 0),
        )
    return dict(
        ledger=field,
        arms=ARMS,
        host=[
            {
                k: x[k]
                for k in "mode delay exit shown submitted requests titles release_to_exit_us done_at_exit".split()
            }
            for x in jobs("host")
        ],
        direct=[
            {
                k: x[k]
                for k in "delay exit pending streamed requests stops success first_ready last_ready gap_us".split()
            }
            for x in jobs("direct")
        ],
    )


def render(d, out, panels, table):
    groups = d["builds"]
    out.extend(
        [
            "## 96 · Did the build finish before the edit?",
            "",
            "Start with all matched background checks. Clean text stops still break the sequence. Direct means a recognised Nova invocation. A usable link requires unique arguments and time, directory, exit and feasible duration, with no contradictory history number. Confirmation also requires an explicit matching number in the returned text.",
            "",
        ]
    )
    lines = []
    for p, title in panels.items():
        v = groups[p]["join_async"]
        lines.append(
            [title]
            + [v.get(k, 0) for k in "n direct primary missing linked confirmed".split()]
        )
    table(
        out,
        [
            "Group",
            "Checks",
            "Direct",
            "One candidate",
            "Missing exit",
            "Usable",
            "Confirmed",
        ],
        lines,
    )
    out.extend(
        [
            "In the comparison, candidate counts were 152, 159, 159 and 157 at upper offsets of 100, 200, 500 and 2,000 ms. Both 30-second displacements gave zero background candidates. Of 387 foreground checks, 167 had unique candidates, 166 usable links and 153 confirmed links.",
            "",
            "The next table starts with the 67 passing results that arrived after at least one further patch. Before and after refer to the last such patch, using one second of margin. The first patch is a separate comparison. In root uses the recorded working directory to resolve relative paths.",
            "",
        ]
    )
    lines = []
    for p, title in panels.items():
        v = groups[p]["confirmed_cross_zero"]
        lines.append(
            [
                title,
                groups[p]["join_cross_zero"]["n"],
                v["n"],
                v["before_first_1000"],
                v["before_last_1000"],
                v["later_than_last_1000"],
                v["last_inside_1000"],
            ]
        )
    table(
        out,
        [
            "Group",
            "Passing crossings",
            "Confirmed",
            "Before first",
            "Before last",
            "After last",
            "In root",
        ],
        lines,
    )
    r = groups["reserved"]
    lines = []
    for m in MARGINS:
        s = r["confirmed_cross_zero"]
        lines.append(
            [m]
            + [
                s[k + "_" + str(m)]
                for k in "last_message last_token last_tool before_last later_than_last".split()
            ]
            + [r["confirmed_async"]["another_" + str(m)]]
        )
    table(
        out,
        [
            "Margin in ms",
            "Before message",
            "Before token",
            "Before tool creation",
            "Before dispatch",
            "After completion",
            "Other decision possible",
        ],
        lines,
    )
    out.extend(
        [
            "The first five counts concern the 61 confirmed passing crossings. The last column counts all confirmed results with a subsequent intervening decision created after estimated finish plus the margin. One of 150 results qualifies throughout. It was a failure. Its three decisions total 48.673 seconds. No evidence of recoverable time follows from that sum.",
            "",
            "With a one-second margin, 37 reporting stretches contained a confirmed passing crossing, 23 included a pass before the last patch and eight included such a pass without a newer observed passing check. Only two of the original 67 had an exact repeat before the next patch. One failed. A changed substring occurred near an error. The full source row and its coordinate did not match.",
            "",
            "## 97 · Is the first stop the end of a coding run?",
            "",
            "Here a normal report can be followed by another assistant decision before the next break. Linked continuations require a completed shell notice between those two positions. A user message always breaks the stretch.",
            "",
        ]
    )
    lines = []
    for p, title in panels.items():
        s = d["reports"][p]
        y = s["reports"]
        c = s.get("continuations", {})
        lines.append(
            [
                title,
                y["n"],
                s.get("with_job", {}).get("n", 0),
                y["resumed"],
                y["continued"],
                c.get("n", 0),
                c.get("tools", 0),
                c.get("edits", 0),
            ]
        )
    table(
        out,
        [
            "Group",
            "Reports",
            "With job",
            "Resumed",
            "Linked",
            "Decisions",
            "Tools",
            "Patches",
        ],
        lines,
    )
    z = trials()
    out.extend(
        [
            "In the comparison, the four linked continuations came from two sessions. The two additional recognised checks both finished within their report decision according to the independent build clock.",
            "",
            "The client experiment comprises 144 isolated OpenCode runs using a scripted loopback receiver. The first two rows use the same schedules. The extra attached controls change a memo or delay the test until after the price edit. The last two rows use the direct API without a CLI.",
            "",
        ]
    )
    lines = []
    for title, rows in (
        ("Standalone", z["cli"]),
        ("Attached", z["common"]),
        (
            "Extra controls",
            [q for q in z["managed"] if q["action"] in ("memo", "late")],
        ),
        ("Attached late", z["late"]),
        ("Direct queued", [q for q in z["direct"] if not q["pending"]]),
        ("Direct pending", [q for q in z["direct"] if q["pending"]]),
    ):
        lines.append(
            [
                title,
                len(rows),
                total(rows, "requests"),
                total(rows, "stops"),
                total(rows, "success") + total(rows, "succeeded") or "—",
                total(rows, "linked") or "—",
            ]
        )
    table(
        out,
        [
            "Schedule",
            "Trials",
            "Requests",
            "Stopped steps",
            "Execution successes",
            "Linked at server",
        ],
        lines,
    )
    out.extend(
        [
            "The standalone reader that waited for drained output and successful process exit found the required reply in all 42 runs. The first stop worked in 30. The median interval from final stop to exit confirmation was 24.71 ms.",
            "",
            "In the 66 attached runs with a result already queued, the observer matched 60 jobs and detected 24 edits after enqueue. Twelve changed a memo without affecting the test. An edit can be real and irrelevant.",
            "",
            "Each of the 12 later attached runs produced an explicit wait and two successful executions. Of 24 direct prompts, first execution success followed delivery in 12. Selecting the first success after delivery of the one required job worked in all 24. Every direct prompt used four requests.",
            "",
            "## 98 · A required test in a terminal command",
            "",
            "Each condition has 12 runs, including six passing and six failing tests. All terminal commands returned zero. The input asks for a verdict and the scripted receiver responds with a submission acknowledgement if only the background launch is available.",
            "",
        ]
    )
    counts = host_counts()
    lines = []
    for k, title in ARMS.items():
        q = counts[k]
        lines.append(
            [
                title,
                q["n"],
                q["requests"],
                q["titles"],
                q["submitted"],
                q["shown"],
                q["done_at_exit"],
                f"{q['release_us'][1] / 1000:.1f}",
            ]
        )
    table(
        out,
        [
            "Condition",
            "Runs",
            "Task requests",
            "Title requests",
            "Submissions",
            "Verdicts",
            "Test ended by exit",
            "Median exit minus release in ms",
        ],
        lines,
    )
    out.extend(
        [
            "Negative time means the command exited before the test could proceed. No child return or result notice was recorded in the 12 pending Caelum runs even after the gate opened and another second elapsed. The records cannot determine the shutdown mechanism. The foreground path delivered every required verdict and kept automatic naming. The native path waited and used another request.",
            "",
            "Times in these last two studies follow imposed delays. Results concern the specified versions, protocols and scripted actions. The desktop, autonomous stopping behaviour and general end-to-end performance were not tested.",
            "",
        ]
    )
