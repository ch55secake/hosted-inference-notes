#import "theme.typ": *
#let title = "What is a second trajectory worth?"
#show: paper.with("04", "A second trajectory", title)
#show table: set text(font: sans, size: 10.4pt, number-width: "tabular")
#show table.cell.where(y: 0): set text(fill: white, weight: "semibold")
#set table(fill: (x,y) => if y == 0 { ink })
#show link: set text(fill: sea)

#opening(title, [The gap between finding a fix and keeping it], size: 25pt)[
  Two coding agents can find different fixes without producing a better program
  between them. We align hidden-test verdicts from three ProgramBench tasks,
  reprice 20,121 coding calls under fresh and resumable histories, and reanalyse
  2,700 published reviews. After three hours per branch, even perfect selection
  of a whole executable trailed one longer chain by 35 net passes. On 30 code
  changes, a second review added 5.67 distinct reference hits on average before
  location filtering and 2.33 after it. An exact early-majority rule preserved
  the ballot but saved only 0.6% of spend. The value of another attempt depends
  on what survives integration.
]

= Two ways out of the same checkout

#let cite04(..ids) = {
  let links = ids.pos().map(n => link(label("p04-ref-" + str(n)), str(n)))
  box([\[#links.join([, ])\]])
}

An hour after two copies of a coding agent parted company, one had made progress on Delta’s diff subcommand. The other had worked out how to show themes. Given a choice between the two executables, which would a user want? The obvious answer, “the one with both features”, was missing from the experiment.

That missing executable is the central difficulty in valuing a second trajectory. We can measure what the two attempts discovered between them and what would survive a choice between their outputs. The difference is work left for somebody else.

We first bound that difference for independent branches. We then price an alternative: let two conversations edit one checkout in turn. Finally, in code review, where the output is a list, we can observe what an actual rule for combining answers would keep.

#drawing(94, [Two uses of the same six agent-hours after a shared starting point. Combining two branches, or deciding which to ship, has to fit the remaining budget.],
  alt:"One six-hour branch or two three-hour branches, each starting at the same program.")[
  #mark(0, 8, 62, "Serial", pos:left, weight:"semibold")
  #bar(66, 1, 337, 22, sea)
  #mark(66, 8, 337, "One checkout  ·  6 hours", color:white)
  #mark(0, 57, 62, "Parallel", pos:left, weight:"semibold")
  #for (j, id) in ("A", "B").enumerate() {
    let y = 36 + j * 30
    bar(66, y, 168.5, 22, mist)
    mark(66, y + 7, 168.5, "Branch " + id + "  ·  3 hours", color:sea)
    seg(235, y + 11, 270, 62)
  }
  #bar(271, 51, 132, 22, sand)
  #mark(271, 58, 132, "Choose or integrate?", color:rust, weight:"semibold")
]

#pagebreak()
= What the two branches found

We reanalysed the RQ3 release of Lyu, Yin and Zhang~#cite04(1, 2). The authors ran GPT-6.1 Sol on three hard ProgramBench construction tasks. Agents could probe a reference executable but could not see the grading tests. After about 8.2 hours per program, two fresh chains started from the same saved tree. Each ran for four roughly three-hour sessions, giving 24 sessions in all.

We matched source runs, checkpoints and trees, then aligned hidden verdicts by test branch and name against the manifests~#cite04(3). We excluded ignored tests, stripped optional `eval.` prefixes and required every occurrence of a repeated key to pass. All counts matched published scores. We retained the study’s denominator of 949 checks for Delta despite 950 active manifest names. The one-hour observation is the sixth ten-minute snapshot.

#figure(
  table(
    columns: (1fr, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right),
    stroke: none, inset: (x: 0.4em, y: 0.28em),
    table.hline(stroke: 0.6pt),
    table.header([Program], [Seed], [A only], [Both], [B only], [Lost A / B]),
    table.hline(stroke: 0.35pt),
    [Delta], [776], [16], [3], [45], [0 / 0],
    [Lightning CSS], [2,413], [39], [5], [32], [15 / 12],
    [Solar], [1,647], [20], [3], [11], [2 / 1],
    table.hline(stroke: 0.35pt),
    [Total], [4,836], [75], [11], [88], [17 / 13],
    table.hline(stroke: 0.6pt),
  ),
  caption: [One hour after branching. The middle three columns partition newly passing checks. Losses count previously passing checks on each branch separately.],
)

Of 174 new passes, 163 belonged to just one chain. Eight old passes were lost by both, leaving 166 net gains between them. Is the small overlap surprising? Two independent uniform draws of subsets of sizes $a$ and $b$ from $f$ initially failing checks have expected intersection $(a b) / f$. Summed across programs this gives 10.2 checks, close to the observed 11. Sparse successes alone can produce striking differences.

At hours 3, 6, 9 and 12, the other branch lacked 137, 71, 54 and 41 of those 163 early discoveries respectively. At the final observation the original finders passed all 163. Lightning CSS accounted for 32 of the 41 remaining differences. Checks cluster around features; the experiment has three programs, not 5,755 independent tasks.

An hour of continuing the earlier conversation yielded 23 net additional passes, against 69 and 86 for the fresh chains. Yet continuation passed 14 previously failing checks missed by *both* fresh chains. For Lightning CSS we used the published uninterrupted resume because the original series has a nearly seven-hour gap. One continuation per seed cannot separate the effect of history from ordinary variation. A and B received identical starting context.

#pagebreak()
= The price of keeping both discoveries

Give each branch $h$ hours. With hidden scores, a perfect selector could pick the better whole program per repository. A more generous selector could pick a different executable for every check. For passing sets $A$ and $B$, the latter gains

$ abs(A union B) - max(abs(A), abs(B)) = min(abs(A without B), abs(B without A)) $

over the former. The union bounds selection between these two outputs. A newly integrated program could exceed it or break checks that both passed.

#figure(
  layout(area => {
    let w = area.width
    let x(n) = 18mm + (w - 24mm) * n / 420
    block(width: w, height: 48mm, {
      set text(font: sans, size: 10.1pt)
      let at(a, b, it) = place(top + left, dx: a, dy: b, it)
      let tag(a, b, n) = at(a - 6mm, b, box(width: 12mm, align(center, str(n))))
      let rows = ((1, 98, 166, 129.5), (3, 204, 299, 239), (6, 299, 381, 404))
      for (i, (h, whole, both, long)) in rows.enumerate() {
        let y = 7mm + 13.5mm * i
        at(0mm, y - 1.2mm, [2 × #h h])
        at(x(0), y, line(length: x(420) - x(0), stroke: 0.35pt + luma(78%)))
        for n in (0, 100, 200, 300, 400) {
          at(x(n), y - 1mm, line(end: (0mm, 2mm), stroke: 0.4pt + luma(65%)))
          if i == 2 { tag(x(n), 43mm, n) }
        }
        at(x(whole) + 1mm, y, line(length: x(both) - x(whole) - 1mm, stroke: 0.9pt + sea))
        at(x(whole) - 1mm, y - 1mm, circle(radius: 1mm, stroke: 0.8pt + sea))
        at(x(both) - 1mm, y - 1mm, circle(radius: 1mm, fill: sea))
        at(x(long), y - 1.5mm, line(end: (0mm, 3mm), stroke: 1.5pt + rust))
        tag(x(whole), y - 5mm, whole)
        tag(x(both), y - 5mm, both)
        tag(x(long), y + 2mm, long)
      }
    })
  }),
  caption: [Net gains across all three programs. Lines run from perfect whole-program selection (open circle) to per-check selection (filled circle). Vertical marks show the mean for one chain running twice as long.],
)

We followed each fresh chain to $2h$ and averaged their endpoints, reusing runs. Excluding the common seed, we repriced session totals at \$2.50 per million fresh input tokens, \$0.10 cached and \$10 generated, including reasoning~#cite04(4). We omitted integration and long-context premiums. Hourly usage was unavailable.

At three hours per branch, splitting cost \$58.00 against \$57.11 for depth. Matching the longer chain’s 239 net passes per \$57.11 therefore required 243 passes. Perfect whole-program selection yielded 204. Integration would have to recover 39 of the 95 further passes in the union before paying for the merge.

At six hours per branch the split cost \$114.22 against \$113.30. Even the union fell 23 passes short: it led by half a check on Delta but trailed by 7 on Lightning CSS and 16.5 on Solar. Parallel branches could still win on elapsed time.

#pagebreak()
= What is a return to an earlier history worth?

Consider one writer at a time. A edits, B sees the edits without A’s investigation, then A resumes with its old investigation and B’s changes. Until that last step an ordinary fresh start can do the same thing. What costs extra is the *return*.

We repriced 20,121 GPT-6.3 Astra calls in 309 segments, holding recorded outputs fixed. Each new request retired both private histories but preserved the dialogue. We switched after an edit once the pre-edit prompt had grown by 16,000 tokens since the last boundary. Fresh conversations received the patch journal; returning ones received intervening changes. A third control also forwarded the last five calls’ source observations to a fresh conversation.

If an edit quoted unchanged or removed lines from an earlier observation of the same file, we charged an extra call to restore any missing results and carried them forward. This gives the replay foresight about later edits but misses dependencies such as build results. We capped prefix reuse at recorded cache hits on restarts and expired parked prefixes after 30 minutes.

#figure(
  table(
    columns: (1fr, auto, auto, auto),
    align: (left, right, right, right),
    stroke: none, inset: (x: 0.4em, y: 0.28em),
    table.hline(stroke: 0.6pt),
    table.header([History policy], [Restores], [Warm USD], [Cold USD]),
    table.hline(stroke: 0.35pt),
    [Reset on follow-up], [373], [1,541.36], [1,797.57],
    [Also reset after edits], [1,337], [1,376.41], [1,919.08],
    [Reset with recent evidence], [1,132], [1,471.08], [2,013.75],
    [Return to A or B], [1,156], [1,461.10], [2,267.16],
    table.hline(stroke: 0.6pt),
  ),
  caption: [Simulated history costs. Cold restarts rewrite the whole prefix. The recorded sequence cost \$1,895.87 at the same assumed rates: \$10 per million fresh tokens, \$0.40 cached and \$40 generated.],
)

The 893 edit-triggered switches included 478 returns. Returning avoided 181 restorations relative to fresh resets, but rereading saved history outweighed those savings. The premium was 6.15% overall. In the 250 of 1,318 request stretches long enough for a return, the warm bill rose from \$882.08 to \$966.76, or 9.60%. This hindsight replay cannot say whether a returning writer would revive a useful idea or repeat an error.

#pagebreak()
= What survives a second review?

IronBee’s release covers 2,700 hosted review runs: 50 pull requests, six models, three effort settings and three repeats~#cite04(5). We reused a previously studied subset of 30 changes from Grafana, Keycloak and Sentry with 83 core issues. We enumerated all assignments of runs to reviewer roles without reusing a run: six ordered pairs for one model, nine for two different models. We averaged counts within each change, then summed. This exploratory comparison uses published grades only for evaluation.

Claude Sonnet 5.5 at low effort found 47 issues on all three runs, 13 on two, four on one and 19 on none. Only the middle two groups can contribute a new hit on the second draw. In either group, exactly two of six ordered pairs miss first and hit second. Taking every finding therefore adds $(13 + 4) / 3 approx 5.67$ issues on average, without assuming independent errors.

Now keep the first review intact and suppress later findings within ten lines of a retained finding from an earlier review in the same file. Only 2.33 of those 5.67 additional hits survive. Changes with every core issue found rise from 12 to 13; without suppression they would reach 15. Proximity can hide a different defect.

Let $H$ count distinct core hits, $G$ reference issues and $F$ findings flagged as false positives by the panel. IronBee uses precision $H / (H + F)$, recall $H / G$ and $F_2 = (5 H) / (4 G + H + F)$~#cite04(6). An audit of 48 flags classified 16 as incorrect, 16 as minor, 13 as real and three as matching reference issues.

#figure(
  table(
    columns: (1fr, auto, auto, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right, right, right),
    stroke: none, inset: (x: 0.28em, y: 0.27em),
    table.hline(stroke: 0.6pt),
    table.header([Review], [Hits], [Flags], [Prec.], [$F_2$], [All], [USD], [Sec.]),
    table.hline(stroke: 0.35pt),
    [One low], [57.0], [74.7], [43.3], [61.5], [12.0], [4.302], [8.46],
    [One default], [57.7], [99.7], [36.7], [58.9], [12.3], [4.723], [17.49],
    [One xhigh], [60.3], [117.7], [33.9], [59.2], [14.0], [6.460], [54.74],
    table.hline(stroke: 0.35pt),
    [Two low], [59.3], [96.5], [38.1], [60.8], [13.0], [6.025], [11.01],
    [Three low], [59.5], [110.7], [35.0], [59.2], [13.2], [6.741], [11.24],
    [Low + Luna], [59.4], [86.3], [40.8], [62.2], [12.8], [4.432], [8.92],
    table.hline(stroke: 0.35pt),
    [Ballot], [55.3], [61.7], [47.3], [61.6], [11.8], [6.741], [11.24],
    [Early ballot], [55.3], [61.7], [47.3], [61.6], [11.8], [6.698], [19.18],
    table.hline(stroke: 0.6pt),
  ),
  caption: [Sonnet reviews with one mixed-model comparison. Precision and $F_2$ are percentages. “All” counts changes with all core issues found, irrespective of flags. Costs cover 30 changes; seconds are median simulated completion times.],
)

The second low-effort review raised recall from 68.7% to 71.5% and added 21.8 flags. A single xhigh review took much longer but cost almost the same per complete review: \$0.461 against \$0.463.

#pagebreak()
= The merger can change the ranking

GPT-6 Luna low added fewer raw hits than another Sonnet (3.22 against 5.67) yet retained slightly more (2.44 against 2.33). Luna added 11.67 flags for about 13 cents in inference. The mixed pair’s $F_2$ advantage over one Sonnet was 0.74 percentage points. A paired bootstrap resampling 30 changes 3,000 times gave a central 95% interval of −1.25 to +2.86 points. Across all 50 changes the advantage was under 0.05 points.

= When the third vote cannot matter

For a majority ballot, each of three low-effort Sonnet reviews contributes its highest-severity finding per fixed ten-line file interval. Ties retain the first. Accept intervals with at least two votes, taking the wording from the earliest supporting reviewer in a fixed order. For sets of intervals $A$, $B$ and $C$, the result has locations

$ M = (A inter B) union ((A without B) inter C) union ((B without A) inter C). $

If $A = B$, the third review cannot alter the locations or their representatives. Otherwise it can swing any interval in the difference. So launch the third review only when the first two sets differ. The entire set must repeat, a distinction from single-answer stopping rules~#cite04(7). The ballot lowered recall to 66.7%. Changes with all core issues and no flags rose from 1.33 with one low review to 2.00.

We simulated three slots using published durations and retries. Repeated Sonnet prompts followed the first stream event, or completion if unavailable. Input writes cost \$2.50 per million, reads \$0.10 with 5% misses charged as writes, and generation \$10~#cite04(8). Different models started together without shared cache. Merging required no inference. Waiting for both initial ballots avoided 22 of 180 possible third launches (12.2%). Those calls were cheap on a warm cache: spend fell just 0.6%, while median time rose by nearly eight seconds.

#data((1fr,auto,auto,auto),([Ballot],[Third calls],[USD],[Median]),(
  ([Always launch],[180 / 180],[6.741],[11.24 s]),
  ([Stop on agreement],[158 / 180],[6.698],[19.18 s]),
), [Call counts cover six orders per change. Costs sum the mean spend per change across 30 changes. Times are medians over all 180 runs.],focus:(1,))

#pagebreak()
= The experiment that would change the conclusion

On unseen repositories, compare continuation, fresh resets, recent-evidence resets and alternating histories from identical revisions. Repeat continuation to measure natural variation. Fix time and dollar limits, charge verification and recovery, and grade a single delivered tree on hidden repairs and regressions. Returning must beat the strongest reset control on verified repairs per dollar. Separately randomise removal of an old diagnosis while retaining instructions, observations and attempted edits.

For review, freeze the merger before collecting new answers. Compare one low review, one xhigh review and the mixed pair under blinded human adjudication. Does the pair uncover more confirmed defects within the same triage time? A review can earn its keep by identifying a defect. A coding branch has to leave behind a program that fixes it.

#heading(numbering:none)[References]
#set text(font:sans, size:10.5pt, fill:quiet)
#set par(leading:.51em,justify:false)
#set enum(spacing:8pt)

+ Lyu, Yin and Zhang. #link("https://arxiv.org/abs/2611.33893")[When Are Parallel Subagents Effective for Coding?] <p04-ref-1> See also the #link("https://github.com/cogito233/subagent-study")[study implementation].
+ Lyu, Yin and Zhang. #link("https://huggingface.co/datasets/cogito233/subagent-study-data/tree/ec9bc182dbd5b2b6e0974082a76b33934dd1756d")[Subagent study data, RQ3, v56 supplement] <p04-ref-2> (#link("https://creativecommons.org/licenses/by/4.0/")[CC BY 4.0]). Checkpoint alignment, set comparisons, regrouping and repricing are adaptations for this analysis.
+ ProgramBench. #link("https://github.com/programbench/programbench/tree/4e8456b721657898378fb2dd532813460fcc4190/src/programbench/data/tasks")[Task manifests for Delta, Lightning CSS and Solar]<p04-ref-3>, revision 4e8456b.
+ OpenAI. #link("https://developers.openai.com/api/docs/pricing")[API pricing] <p04-ref-4> and #link("https://developers.openai.com/api/docs/guides/prompt-caching")[prompt caching]. Price scenarios dated 25 December 2026.
+ IronBee. #link("https://github.com/ironbee-ai/code-review-benchmarks/tree/d7300e86b568dad527f501f50510ab5bdbff3bb5/results/dataset")[Code review benchmark: published run, issue and finding tables]<p04-ref-5>, revision d7300e8. Derived from the #link("https://github.com/withmartian/code-review-benchmark/tree/e616e849755441da38f18bf3adba2c9583b03803")[Martian benchmark].
+ IronBee. #link("https://github.com/ironbee-ai/code-review-benchmarks/blob/d7300e86b568dad527f501f50510ab5bdbff3bb5/docs/METHODOLOGY.md")[Scoring methodology] <p04-ref-6> and #link("https://github.com/ironbee-ai/code-review-benchmarks/blob/d7300e86b568dad527f501f50510ab5bdbff3bb5/results/fp_audit/merged.json")[false-positive audit].
+ #link("https://arxiv.org/abs/2612.08857")[First-to-Repeat] <p04-ref-7> and its #link("https://github.com/Bar-A-94/F2R")[single-answer implementation].
+ Anthropic. #link("https://platform.claude.com/docs/en/build-with-claude/prompt-caching#when-a-cache-entry-is-available")[When a cache entry is available] <p04-ref-8> and #link("https://platform.claude.com/docs/en/about-claude/pricing")[model pricing].
