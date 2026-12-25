#import "theme.typ": *
#let title = "Canopy: buying time with a shared prefix"
#show: paper.with("01", "Canopy", title)

#opening([Canopy: buying time\ with a shared prefix], [The economics of parallel generation in hosted code review], size: 28pt)[
  Combining reviews saves input tokens, but one worker must then write several
  answers in sequence. Canopy spends some of those savings on concurrent
  generation. In a replay of 30 held-out pull requests, its richer search cut
  mean completion time by 5.1% against adaptive batching with exact prefix
  reuse at equal expected cost. Twenty requests tied. A simpler change mattered
  more where launches were staggered: releasing workers when the first response
  started cut simulated median time to all three reviews from 24.83 to 11.89
  seconds. A dedicated warmup took 12.00 seconds. Neither replay establishes
  that splitting preserves review quality.
]

= The queue and the exporter

Three reviewers work on the same revision. X needs both a queue and a telemetry
exporter, Y only the queue, Z only the exporter. If X puts the queue first, Y
can reuse it. Z cannot skip over the queue to pick up a cached exporter. What
appears to be a question of file overlap is a question of _order_.

#drawing(104, [Two ways to serve three workers. Aligned dark segments share an exact prefix. The pale exporter on the left is paid for twice. The extra files on the right make the entire prefix reusable. Private tails carry each assignment.],
  alt: "In exact prompts X and Y share a queue prefix. Padding gives every reviewer both files.")[
  #for (col, lab) in ("Exact inputs", "Common superset").enumerate() {
    let x = 205 * col
    mark(x + 19, 2, 173, lab, pos: left, color: sea, weight: "bold")
    for (i, id) in ("X", "Y", "Z").enumerate() {
      let y = 20 + i * 25
      mark(x, y + 6, 15, id, weight: "semibold")
      let u = x + 19
      if col == 1 or i < 2 {
        bar(u, y, 56, 19, sea)
        mark(u, y + 6, 56, "Queue", color: white)
        u += 57
      }
      if col == 1 or i != 1 {
        bar(u, y, 65, 19, if col == 1 { sea } else { sand })
        mark(u, y + 6, 65, "Exporter", color: if col == 1 { white } else { rust })
        u += 66
      }
      bar(u, y, 51, 19, pale)
      mark(u, y + 6, 51, "Tail " + id, color: quiet)
    }
  }
]

An alternative is to give X and Y to one worker. It reads the queue once,
without a cache, and produces two judgements. If each judgement is a line or
two, this is attractive. If each takes a minute to generate, the second has
to wait almost a minute to begin.

Canopy chooses which assignments share an answer and which answers share a
prefix. The objective is the time until the _last_ required answer arrives.
All work must be ready together: a review that depends on an unwritten patch
cannot be moved forward by rearranging the prompt.

#pagebreak()
= The price of an extra reader

At GPT-6.3 Astra short-context rates we pay US\$8 per million fresh tokens,
\$10 for a cache write, \$0.40 for a read and \$40 for generation, including
reasoning #c(1, 2). A thousand tokens of exporter code cost 1.60¢
for two fresh copies. A separate warmup and three reads cost 1.12¢. In general,
if $k$ workers need a block but $n$ receive it, a write pays for itself when

$ w + n r < k u, quad "or" quad n < (k u - w) / r. $

Here $w$, $r$ and $u$ are the write, read and fresh rates. For $k=2$ the
fifteenth reader breaks even. But at three readers the saving on the block
is only \$0.0048: 120 additional generated tokens would spend it.

= Six files, four planted faults

We copied the six changed Go files in Nova pull request (PR) 75 #c(3) and
introduced four single-line faults: a background-mode condition, a counter
reset, an off-by-one test expectation and a percentile index. Two files
remained clean. These were changes to a fixture, not defects attributed to
the shipped patch. GPT-6.3 Astra Max workers saw the contract, changed lines
and numbered source. Each file could contain at most one faulty added line.

#data((1fr, auto, auto, auto, auto, auto),
  ("Arrangement", "Right", "Tokens", "Span", "Tool loop", "Upfront"),
  (
    ("One answer", "6/6", "235", "13.52 s", "$0.429", "$0.331"),
    ("Three, exact", "6/6", "280", "14.52 s", "$0.621", "$0.387"),
    ("Three, padded", "6/6", "295", "14.52 s", "$0.694", "$0.376"),
  ),
  [Live fixture. Tokens cover final generation only. Span runs from the first worker request to the last streamed answer. Tool-loop prices apply list rates to both recorded calls, treating fresh input as writes. Upfront prices are hypothetical.],
)

Six workers started together. Each read its files in parallel, then answered.
Both splits reused X, the slowest worker, hence the identical times. We scored
the faulty and corrected lines, accepting an equivalent percentile formula
after checking all permitted sample sizes, 1–256. No build was run.

The last column removes the read round, supplies the files upfront and holds
final generation fixed. It assumes a warm 2,048-token header, 128 private
tokens per answer and one prewarm for either split. The exact prewarm marks
4,823 common tokens and another 4,216 for X and Y. Padding adds the 2,831
tokens needed by X and Z. It wins a cent over the exact split. Neither beats
the single short answer.

#pagebreak()
= A ceiling on the input saving

How much is left to optimise after ordinary batching? We took first-parent
changes from 25 November to 24 December 2026 UTC with nonempty Go or Rust
edits: Caelum contributed 288 changes, Nova 45 and Conflux 47. The 4,751
assignments each contain a changed file’s diff, its new source where available,
and up to four files defining identifiers in the edit. Rare names rank first;
these are lexical matches, not resolved dependencies. The review requests
are constructed. Before deduplication they use 61.67 million source tokens.

We allow 32,768 source tokens per assignment and 65,536 per group, plus
private diffs and 128 instruction tokens per assignment. Each assignment
generates exactly 512 tokens. The header is warm; each new cache level, up
to three, pays for its ancestors. Table 2 assumes every planned read hits.

#data((1fr, auto, auto, auto),
  ("Plan on 380 revisions", "Answers", "Warmups", "USD"),
  (
    ("Separate, no shared source", "4,751", "0", "632.67"),
    ("Separate, exact prefixes", "4,751", "1,844", "505.34"),
    ("Separate, padding allowed", "4,751", "716", "482.98"),
    ("Greedy groups of up to four", "1,330", "0", "482.08"),
    ("Greedy groups of up to sixteen", "819", "0", "447.96"),
    ("Up to sixteen, pair search and exact reuse", "1,004", "278", "420.75"),
    ("One copy per revision, limits relaxed", "380", "0", "379.86"),
  ),
  [Simulated Astra prices. Greedy grouping starts with the next file in revision order, then takes the assignment sharing the most source. Pair search also tries merging the two groups with the largest overlap first.],
  focus: (5, 6),
)

The last row charges once per distinct file per revision at the cheapest fresh
rate, retains all private work and output, and removes the context and group
limits. Under these assumptions even a perfect planner could trim only 9.7%
from \$420.75. Adding exact reuse to greedy groups already reaches \$427.59.
The extra search saves 1.6% against this control.

Padding adds 44.95 million tokens. Repricing just 5% of shared reads as
writes reverses its lead over the separate exact plan: \$521.17 versus \$520.11.

#lead[Spending the difference.] At roughly \$448, eight slots, 5% missed reads
and three-second warmups, varying the group cap reduces summed simulated
completion times from 6.98 to 6.14 hours. Exact reuse permits shorter answers
in parallel: 3.67 hours. Pair search brings that to 3.28. This first timing
model waits for all warmups and gives every assignment the same length. A
call generating $g$ tokens takes $3+10.5g/512$ seconds. A stronger test needs
the variation real reviews exhibit.

#pagebreak()
= How long is a review?

IronBee’s published runs on CodeReviewBench #c(4, 5) let us measure whole
answers. We joined usage, durations, finding lengths and judge decisions for
50 PRs across five projects, 673 changed files and 158 core issues. Three
models, three effort settings and three repeats yield 1,350 reviews. Each
reviewer saw the whole change in one prompt.

#data((1fr, auto, auto, auto, auto),
  ("Model and effort", "Tokens/file", "Median", "Complete", "Strict"),
  (
    ("GPT-6.1 Sol · low", "29", "6.91 s", "18", "7"),
    ("GPT-6.1 Sol · xhigh", "525", "104.60 s", "27", "8"),
    ("Claude Sonnet 5.5 · low", "73", "8.89 s", "58", "5"),
    ("Claude Sonnet 5.5 · xhigh", "591", "54.48 s", "70", "2"),
    ("Gemini 4 Argon · low", "61", "14.41 s", "34", "3"),
    ("Gemini 4 Argon · high", "995", "132.01 s", "46", "12"),
  ),
  [Observed whole-PR results, 150 reviews per row; outer effort levels shown. Complete means every core issue found. Strict also requires zero panel false positives. Tokens/file divides total generation by total file appearances.],
)

Sol at high effort makes the original 512-token assumption look reasonable
in aggregate. Across individual runs, however, output divided by file count
ranges from 235 at the tenth percentile to 2,077 at the ninetieth. Worse for
a scheduler, 91.6% of generation consists of reasoning tokens with no file
labels. There is no observed per-file service time.

Repeated attempts do little for the strict measure. Even a perfect judge
stopping at the first strict Sol xhigh answer in three attempts succeeds
on just four of 50 PRs. Incomplete reference lists also make this a severe
test of potentially useful findings.

#lead[Forecast.] For each file $i$ with diff length $d_i$, define a positive
weight $a_i$. For a PR with $N$ files, forecast its generation $hat(g)_i$ as

$ a_i = sqrt(min(8192, d_i + 64)), quad hat(g)_i = g_0 N a_i / (sum_j a_j). $

The effort prior $g_0$ is 512 for Sol xhigh and 32 for low; forecast speed
is 64 tokens per second. The scheduler never sees the eventual review.

#lead[Replay.] Once the plan is fixed, allocate visible generation in proportion
to the characters in findings attributed to each file. Divide reasoning equally
between that distribution and the diff weights. If there are no located
findings, use diff weights alone. This conserves the measured total before a
128-token overhead per additional answer. It cannot recover the reasoning
that different prompts would actually induce.

#pagebreak()
= Giving the control a fair chance

We reserve Grafana, Keycloak and Sentry for comparison: 30 PRs and 372
files, separate from Cal.com and Discourse. Aggregate statistics were visible
during design. Each job receives its diff, 128 tokens of framing, its numbered
post-change file where available and up to four changed neighbours by shared
rare names. Reconstructed source plus diff lengths differ from reported Sol
inputs by a median absolute 1.03% across all 50 PRs.

#lead[The control] tries greedy overlap at multiple group caps and balances
longest forecast jobs first across candidate group counts. #lead[Canopy] also
tries pair-first merges and packs for overlap under a soft generation ceiling.
Both can send one prompt, skip caching, or order exact shared prefixes by
reader count or duplicated tokens. A parent and its first child can be written
in one warmup. Each branch proceeds as soon as its own prefix is ready.

All PRs fit under Sol’s 272,000-token short-price threshold #c(6). A whole review buys each
file once. At precisely that price, conserved output leaves no room even for
extra header reads. Give each scheduler 10% more _input_ money across the
portfolio. From each PR’s lower convex cost–time envelope, buy incremental
forecast seconds saved per dollar in descending order. Randomise at most one
marginal choice. Equal spend is an expectation, not a per-run guarantee.

#data((1fr,auto,auto,auto,auto),
  ("Sol xhigh, 30 PRs", "USD", "Answers", "Warms", "Mean/PR"),
  (
    ("One answer per PR", "4.483", "30.0", "0.0", "106.43 s"),
    ("Adaptive, no source cache", "4.731", "36.8", "0.0", "99.39 s"),
    ("Adaptive with exact reuse", "4.731", "40.8", "6.8", "94.13 s"),
    ("Canopy", "4.731", "49.7", "11.0", "89.36 s"),
  ),
  [Simulated times and expected calls for one pass. Sol rates per million: \$2 fresh, \$2.50 write, \$0.10 read, \$10 generated. Each PR runs in isolation with eight slots and a full one-million-input-token bucket refilling each minute.],
  focus: (3, 4),
)

Service starts at 1.55 seconds plus one second per 25,000 input tokens,
counting hits at a tenth. The remainder of each observed duration sets the
replay decode rate, floored at 1 ms per token. We charge 5% of shared reads
as rewrites, allow one full paid retry after one second for 1% of answers
and 2% of warms, and add 1.25 seconds locally plus 20 ms per request. Each
published repeat encounters 16 simulated combinations of misses and retries.

For both schedulers a ready request with the longest predicted remaining
chain has priority. No work on a different PR competes for its slots. Mean
completion time therefore measures user wait, not saturated service throughput.

#pagebreak()
= An average that almost nobody saw

Mean time falls by 4.77 seconds per PR, or 5.07%. The median across the
weighted replay outcomes falls from 91.98 to 83.60 seconds, a 9.11% saving.
Yet the median _paired_ improvement is zero. The first median comparison
asks where the middle of each distribution lands. The second compares each
PR’s mean time under both policies, then takes the middle change.

#drawing(125, [Per-PR reduction in mean time, sorted. Each bar or dot is one held-out PR. Three reach a 20% improvement. The longest regression, on a 106-file change, takes 130.1 seconds instead of 98.8.],
  alt: "Two PRs slow down, twenty tie and eight speed up. Paired savings range from minus 31.71 to plus 46.52 percent.")[
  #let vals = (-31.71, -.61) + (0,) * 20 + (7.46, 8.10, 11.61, 17.04, 18.74, 32.88, 38.18, 46.52)
  #for n in (-20, 0, 20, 40) {
    let y = 64 - 1.2 * n
    mark(0, y - 3.5, 30, str(n) + "%", pos: right, size: 9.5, color: quiet)
    seg(36, y, 406, y, color: if n == 0 { quiet } else { rule }, thick: .48)
  }
  #for (i, n) in vals.enumerate() {
    let x = 38 + 12.32 * i
    if n == 0 { dot(x + 4.5, 64, 2.05, quiet) }
    else { bar(x, calc.min(64, 64 - 1.2 * n), 9, calc.abs(n) * 1.2, if n > 0 { sea } else { rust }) }
  }
  #mark(38, 111, 96, "2 slower", pos: left, color: rust, weight: "semibold")
  #mark(140, 111, 95, "20 tied", color: quiet, weight: "semibold")
  #mark(305, 111, 100, "8 faster", pos: right, color: sea, weight: "semibold")
]

Resampling paired PRs 1,500 times gives a descriptive 95% interval of
−0.07% to +11.91% for the reduction in mean time. The three projects are
not a random sample. On low effort the means are 7.92 and 7.84 seconds;
the adaptive control without source caching also takes 7.84 seconds.

#lead[What would perfect forecasts buy?] Let both schedulers choose with
hindsight, using each candidate’s realised mean time across repeats and
risk scenarios. Canopy beats the ordinary control by 16.3% but the equally
informed control by only 1.58%. This bounds the value of choosing among
the tested options with one decision per PR, not all possible schedules.

#lead[What would change the result?] On all 50 PRs the mean advantage is
4.61%. It shrinks to 1.59% with two slots and 1.51% with a separate budget
per PR. Moving the fraction of reasoning assigned by finding length from
zero to 90% shifts it from 5.58% to 3.88%. Raising the cost of extra answers
from zero to 512 generated tokens takes it from 5.46% to 2.95%. On the
original 380 changes, two draws of uneven synthetic lengths and service
risks give 2.81% and 3.41%. The earlier 10.8% used a simpler control.

This distinction matters for engineering effort. A planner that knew which
file would dominate generation could improve the simple schedule too. Giving
only the richer planner that information would misprice its search.

#pagebreak()
= The first response is a clock

Suppose three independent reviewers already receive the same prompt. The
text need not change at all. Claude makes a cache entry available when the
first response starts #c(7). One reviewer can therefore do useful work while
the other two read the prefix it has just written.

#drawing(88, [An illustrative three-worker launch. The leader’s first stream event releases both peers. Waiting for its final token would postpone the same two answers by the length of the dark segment.],
  alt: "The two followers start at the end of the leader’s initial input processing, while its answer continues.")[
  #mark(64, 1, 79, "Input", color: rust, weight: "semibold")
  #mark(150, 1, 151, "Leader’s generation", color: sea, weight: "semibold")
  #for (i, lab) in ("Leader", "Peer 1", "Peer 2").enumerate() {
    let y = 18 + 20 * i
    let x = if i == 0 { 64 } else { 145 }
    let w = if i == 0 { 81 } else { 28 }
    mark(1, y + 4, 53, lab, pos: left)
    bar(x, y, w, 14, sand)
    bar(x + w, y, (162, 227, 183).at(i), 14, sea)
  }
  #seg(145, 12, 145, 79, color: rust, thick: 1.2)
  #dot(145, 18, 2.7, rust)
  #mark(152, 77, 208, "Release on stream start", pos: left, color: rust, size: 9.3)
]

For 48 PRs we replay three Sonnet 5.5 low reviews in all six orders, excluding
one missing signal and one retry. We keep durations and findings fixed, with
three slots and no latency discount. The first event proxies readiness and
the length of a separate warmup. All later readers hit; none do before.
The eight-second stagger follows a public reviewer #c(8).

For worker durations $t_1,t_2,t_3$ and stream start $s$ on the first worker,
the gate completes at $max(t_1,s+t_2,s+t_3)$. A separate warmup takes
$s+max(t_1,t_2,t_3)$. The two tie whenever a follower runs longest.

#data((1fr, auto, auto, auto, auto),
  ("Launch rule", "USD", "All done", "First complete", "By 15 s"),
  (
    ("Together, uncached", "20.84", "9.40 s", "8.48 s", "77.6%"),
    ("At 0, 8 and 16 seconds", "11.27", "24.83 s", "9.42 s", "65.7%"),
    ("After leader finishes", "10.15", "17.96 s", "9.42 s", "66.9%"),
    ("Dedicated warmup", "10.48", "12.00 s", "11.08 s", "52.0%"),
    ("After stream starts", "10.15", "11.89 s", "9.27 s", "72.4%"),
  ),
  [Simulated price for 48 triples and median times. First complete is conditional on the 24 PRs where any one answer found all core issues. The final column counts the fraction of all core issues returned in finished reviews by 15 seconds.],
  focus: (5,),
)

Per million tokens we charge \$2 for uncached input, \$2.50 for a write,
\$0.10 for a hit and \$10 for output. The observed runs had no cache hits.

The gate halves the staggered wait for _all_ answers but advances the first
complete one by only 0.15 seconds. A service must still recognise it. Against
dedicated warmup the median all-done advantage is just 0.11 seconds.

#pagebreak()
= The deadline that matters

A reviewer is paid to catch defects. Even if each split reproduced exactly
the findings of its original Sol xhigh review, just 17 of the 90 held-out
reviews would be complete and five strict. Both policies would deliver an
expected 14.94 complete reviews by 120 seconds, including all five strict
ones. Incomplete reviews account for 82% of control time and 85% of the
seconds saved. No split answers were generated in this replay. A changed
partition could hide a dependency, duplicate a finding or improve focus.

For an existing parallel reviewer, the first experiment should compare the
event gate with a dedicated warmup. Match the exact marked prefix, model
and settings. Wait outside the worker limit for `message_start` with the
expected cache usage; release peers on failure or timeout. On OpenAI use
the documented prewarm completion signal #c(2). Loupe already groups files
and coordinates warmup; both database and production review systems provide
precedents for explicit reuse #c(9, 10, 11).

Only then should extra search face a live trial. Randomise whole PRs against
adaptive batching with exact reuse at equal provider limits. Measure actual
cache reads, generated tokens, retries, reconciliation time and the cost of
triaging false alarms. Have independent judges check completeness. Require
a 20% lower median time to equally good results at equal total spend. The
present evidence favours a small launch rule over a new scheduling system.

The three comparisons answer different questions: the Nova fixture tests a
short reply, the split replay prices an unobserved partition, and the gate
replay changes only launch times. Their savings cannot be added.

#sources((
  ("https://developers.openai.com/api/docs/pricing", [OpenAI. _API pricing._ Standard text rates, short-context tier. December 2026.]),
  ("https://developers.openai.com/api/docs/guides/prompt-caching", [OpenAI. _Prompt caching._ Responses API guide: explicit breakpoints and prewarming.]),
  ("https://github.com/ch55secake/nova/pull/75", [Nova. _Report queue health on background trace requests._ Pull request 75, source revision `9c4bf985f2`.]),
  ("https://github.com/ironbee-ai/code-review-benchmarks/tree/d7300e86b568dad527f501f50510ab5bdbff3bb5", [IronBee. _Code review benchmarks._ Public runs, timings and panel decisions, revision `d7300e8`.]),
  ("https://arxiv.org/abs/2611.26942", [_CodeReviewBench: An Automated Benchmark for Evaluating the Software Factory._ arXiv:2611.26942 (2026).]),
  ("https://developers.openai.com/api/docs/models/gpt-6.1-sol", [OpenAI. _GPT-6.1 Sol._ Model specification and context pricing.]),
  ("https://platform.claude.com/docs/en/build-with-claude/prompt-caching#when-a-cache-entry-is-available", [Anthropic. _Prompt caching._ Claude API guide, “When a cache entry is available”.]),
  ("https://github.com/zbedforrest/pr-review-server/blob/1af7ab5904c61cf1d0bcbcc4452ec43005c5406c/pkg/reviewer/service/review_helpers.go#L173-L205", [PR Review Server. _Review helpers._ Staggered dispatch, revision `1af7ab5`, lines 173–205.]),
  ("https://github.com/context-labs/loupe/releases/tag/v0.49.0", [Context Labs. _Loupe_, release 0.49.0. Review sharding and coordinated prewarming.]),
  ("https://arxiv.org/abs/2612.10198", [_SWAN-AISQL: Relational Techniques for Efficient Semantic Query Execution._ arXiv:2612.10198 (2026), §§3.4, 4.3.3.]),
  ("https://arxiv.org/abs/2612.17494", [_Scaling Engineering Judgment at Roblox: Building Safe Autonomy into AI Code Review._ arXiv:2612.17494 (2026), §7.3.]),
))
