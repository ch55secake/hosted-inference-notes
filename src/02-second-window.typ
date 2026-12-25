#import "theme.typ": *
#let title = "The price of a second window"
#show: paper.with("02", "The second window", title)

#opening(title, [When should a code reviewer pay to see a file twice?])[
  A price jump at 100,000 input tokens can make three overlapping prompts
  cheaper than one. We derive a lower bound on the payload needed to put
  every file pair together, then price such designs against a compact
  one-call representation. Across 50 public changes, the estimated saving
  from overlap is 12.3%; disjoint groups cost less still. On a separate
  set of 110 repository questions, one relevance-ranked window contains
  every cited line together 98 times, versus 90 for a three-window pair
  cover. This measures available evidence, not answer accuracy. Six blind
  reviews of one change illustrate how equal topic scores can conceal
  differences in what reviewers notice.
]

= A discontinuity in the bill

Suppose the definition of a cancellation flag lives in one file, the code
that sets it in a second, and the code that acts on it in a third. Splitting
the files among reviewers is cheap. Yet a reviewer can miss the contradiction
between the setter and the reader if they never appear together.

Claude Haiku 5.5 charges five times its short rates when a prompt exceeds
100,000 tokens. The multiplier applies to the _whole_ request, including
cached input and output #c(1). With 120,000 tokens in three equal groups,
there is an intriguing middle course.

#drawing(113, [The triangle sends each group twice and puts each pair in one prompt. At \$0.10 per million short input tokens it costs 2.4¢. These prices exclude framing, cache operations, output and integration.],
  alt: "Triangle vertices A, B and C form prompts AB, AC and BC. Uncached input costs six cents whole, 1.2 cents disjoint and 2.4 cents in pairs.")[
  #for (x, y, xx, yy) in ((67, 15, 18, 91), (67, 15, 116, 91), (18, 91, 116, 91)) {
    seg(x, y, xx, yy, color: sea, thick: 1.6)
  }
  #for (x, y, name) in ((67,15,"A"), (18,91,"B"), (116,91,"C")) {
    dot(x, y, 11, sea)
    mark(x - 11, y - 3.8, 22, name, color: white, weight: "bold", size: 11)
  }
  #mark(12, 43, 22, "AB", color: quiet)
  #mark(101, 43, 22, "AC", color: quiet)
  #mark(57, 97, 21, "BC", color: quiet)
  #for (i, name, cost, width) in ((0, "One long window", "6.0¢", 183), (1, "Disjoint windows", "1.2¢", 36.6), (2, "Three pairs", "2.4¢", 73.2)) {
    let y = 6 + i * 35
    let hue = (rust, quiet, sea).at(i)
    mark(166, y, 184, name, pos: left, weight: "semibold")
    bar(166, y + 13, width, 9, hue)
    mark(361, y + 12, 43, cost, pos: right, color: hue, weight: "bold", size: 11)
  }
]

This buys a precise guarantee: for any _two_ files, some reviewer receives
both. No reviewer receives all three groups. A bug that requires tracing the
flag from definition through assignment to use can still escape. Before
pricing that risk we need to know how much duplication the guarantee itself
requires.

#pagebreak()
= What an all-pairs guarantee costs

Let file $i$ occupy $w_i$ tokens, let $S=sum_i w_i$ and let $L<S$ be the
maximum payload after framing. Files are indivisible; assume each fits
individually. A family of windows covers pairs if every two distinct files
occur together at least once. Write $r_i$ for the number of windows containing
file $i$.

#lead[Lower bound.] A file appearing once would have to meet every other
file in its sole window. That window would have size $S$, a contradiction.
Every file must therefore appear at least twice. Two windows cannot suffice:
both would then contain all files. More generally, the companions of file
$i$ must fit into $r_i$ spaces of size $L-w_i$, so for $w_i < L$,

$ r_i >= ceil((S-w_i)/(L-w_i)), quad sum_i r_i w_i >= 2 S. $

If any pair is too large, no solution exists. If three groups fit two at a
time, the triangle attains both the two-copy bound and the minimum of three
windows. This is optimality in _payload_, before any header, output, merge
or cache bill. Unequal files can force more copies.

#drawing(108, [A nine-group construction. Each panel highlights one three-group window. Taking all three translates in each of the four directions yields twelve windows. The sloping lines wrap at the grid boundary.],
  alt: "Four 3 by 3 arrays highlight respectively a row, a column, a rising diagonal and a wrapped falling diagonal.")[
  #for (j, title, selected) in ((0,"Rows",(1,2,3)), (1,"Columns",(2,5,8)), (2,"Slope −1",(3,5,7)), (3,"Slope +1",(2,6,7))) {
    let x = 50 + j * 102
    mark(x - 46, 0, 92, title, weight: "semibold", color: sea)
    for k in (0,1,2) {
      seg(x - 27, 32 + k*27, x + 27, 32 + k*27, color: rule, thick: .6)
      seg(x - 27 + k*27, 32, x - 27 + k*27, 86, color: rule, thick: .6)
    }
    for k in range(9) {
      let u = x + (calc.rem(k, 3)-1)*27
      let v = 32 + calc.floor(k/3)*27
      let active = k+1 in selected
      dot(u,v,9.6,if active { sea } else { pale })
      mark(u - 10, v - 3.5, 20, str(k+1), color: if active { white } else { quiet }, weight: if active { "bold" } else { "regular" })
    }
  }
]

Nine equal groups with room for only three per window need at least four
appearances each by (1). Number the rows and columns from zero. Take the
three rows and the lines $y=a x+b$ modulo three for $a,b in {0,1,2}$,
where $x$ is the row and $y$ the column. Two points in distinct rows fix one
slope and intercept; points in one row meet there. The twelve triples cover
all 36 group pairs exactly once. A pair of files _within_ a group meets four
times. In practice we check coverage on the files after packing.

#pagebreak()
= First make the single window smaller

We use the Haiku 5.5 low-effort portion of IronBee’s public review benchmark
#c(2): 50 pull requests (PRs), three whole-change runs each. Just eight
prompts exceed 100,000 tokens. They account for 75.9% of uncached spend.
The other 42 are left at their published price, with the same retry assumption
as the eight. A saving on a large PR matters twice: it can remove tokens and
move _all remaining tokens_ to a cheaper tier.

The original format sends a numbered post-change file and a separate
patch. We first retain a line number only every twentieth line. Next we try
an equivalent of a full-context diff #c(3): keep deletions, additions and
context, filling gaps between hunks from the file. Removing deletion lines
and projecting the remaining lines must recover the entire post-change
source in order. Otherwise, or when shorter, keep the separate version.

#data((1fr, auto, auto, auto, auto),
  ("Benchmark change", "Original", "Sparse", "Compact", "Pair menu"),
  (
    ("Cal.com 10967", "139,107", "111,674", "101,480", "Triangle"),
    ("Cal.com 11059", "123,449", "101,334", "89,119", "Single"),
    ("Cal.com 7232", "115,390", "87,914", "81,911", "Single"),
    ("Discourse Graphite 10", "113,730", "90,334", "81,608", "Single"),
    ("Discourse Graphite 7", "130,478", "96,131", "84,944", "Single"),
    ("Keycloak 37038", "124,036", "103,183", "84,530", "Single"),
    ("Keycloak 37429", "322,813", "286,100", "262,333", "Grid"),
    ("Sentry Greptile 5", "359,057", "296,279", "244,706", "Grid"),
  ),
  [Input tokens per PR. Original counts were recorded by the provider. Sparse and compact counts are estimates. The right column is the predicted cheapest choice when every file pair must meet. Five of eight need no split.],
  focus: (1, 7, 8),
)

We preserve the benchmark’s patch-only files and character caps: 40,000
per patch, 60,000 per source file and 500,000 across source files. Each PR’s
`o200k_base` lengths are rescaled to its original Claude count after reserving
2,048 tokens for framing. We target 97,000 rather than 100,000. Even so, the
first PR is perilously close to the price step. Recount final messages with
the provider #c(4); a new display format may also need local line remapping.
The line check guarantees neither identical tokenisation nor equal attention.

Of 313 changed-file entries, 278 included source. The projection succeeded
for 277. A 5% reduction in estimated payload puts Cal.com 10967 at 96,507
tokens, inside the planning margin. That small revision to a count eliminates
two workers and the merge without removing a single file.

#pagebreak()
= Paying for the answers

The planner considers a single prompt, disjoint groups, all two-group
combinations on up to eight groups, and triple systems on seven or nine
groups. Files are assigned largest first to the lightest group. A split can
repeat the diff in every prompt or pack it with its file. We pick the cheapest
forecast plan at 2,048 output tokens per worker, then charge _each_ worker
the entire observed output length of the corresponding original run. We
average over the three runs, not over hypothetical new answers.

#data((1fr, auto, auto, auto),
  ("Options allowed", "Workers", "Merges", "USD / 50"),
  (
    ("Original numbered source and diff", "8", "0", "1.020"),
    ("Sparse numbering, separate diff", "8", "0", "0.768"),
    ("Best one-call format, including fusion", "8", "0", "0.625"),
    ("Compact plus triangle", "10", "1", "0.591"),
    ("Compact plus the pair-cover menu", "32", "3", "0.548"),
    ("Compact plus disjoint groups", "13", "3", "0.373"),
    ("Patches alone on the eight", "8", "0", "0.334"),
  ),
  [Modelled cost of one pass over all 50 PRs. Call counts cover the eight large PRs only, before retries. Disjoint groups and patches relax the evidence requirement. None of the transformed Haiku prompts was run.],
  focus: (3, 5),
)

Short rates per million are \$0.10 fresh, \$0.125 write, \$0.01 read and
\$0.50 output. A worker writes a common prefix for peers sharing its first
group #c(5). We price 5% of hits as rewrites and 1% of calls as a full paid
repeat without cache credit. A merge reads all answers plus 512 tokens and
generates 1,024; its own input can cross the price step.

#lead[The margin.] Pair coverage saves 12.3% against compact one-call inputs
but costs 46.7% more than disjoint groups. Without cache it costs \$0.581;
doubling worker output raises it to \$0.619. Repeating a compact review
whenever a split is suspect consumes the saving at probability

$ p^* = (0.62469 - 0.54764) / 0.33047 approx 23.3%. $

The denominator is the cost to redo all three split PRs. The triangle menu
splits only one PR, with a full redo cost of \$0.05625. Holding the selected
plans fixed, the two menus cross at a 15.9% redo probability. At 20% the
larger menu costs \$0.614, more than the triangle option at \$0.602. A planner
that knows the risk could revert to the simpler option. A planner pricing
only the first attempt has created 24 extra workers to reconcile.

#pagebreak()
= Do the right files meet?

To test the guarantee against a different task, we reconstructed the 14
Python repositories pinned by _Scaling Proactive Compute_ for SWE-QA-Pro
#c(6, 7). Across 140 questions, 110 reference answers cite at least one
uniquely resolvable Python path and valid line number. We find 561 distinct
locations when counted within questions. Eighty-one questions cite more
than one file. The selector sees the question and source, never the reference.

For scoring, an exact path takes precedence. Otherwise a suffix must identify
a single file at the pinned revision. We discard ambiguous paths, missing
line numbers and out-of-range locations, then remove duplicates.

For question $q$, let $E_q$ be its set of resolved locations and $W_j$ the
locations available in prompt $j$. Our score is

$ H(q) = max_j bold(1) [E_q subset.eq W_j]. $

The maximum is outside the test. Sending one cited line to worker X and
another to worker Y earns nothing unless one worker sees both. This is
deliberately stricter than taking the union, yet it says nothing about
whether the worker reads, understands or needs those lines.

#data((1fr, auto, auto),
  ("Source selection", "Windows", "All together / 110"),
  (
    ("Best two of three balanced groups", "1", "66"),
    ("Best pair, remaining group separately", "2", "69"),
    ("Two pairs sharing the best group", "2", "86"),
    ("All three balanced pairs", "3", "90"),
    ("Ranked 48-line chunks", "1", "86"),
    ("Ranked whole files", "1", "98"),
    ("Ranked files, then overlapping complement", "2", "105"),
    ("Add a ranked third view, no pair guarantee", "3", "107"),
  ),
  [Evidence colocation at the same maximum payload per prompt within each repository. The cap ranges from 12,988 to 280,948 tokens, typically about two-thirds of the Python source. Neither total cost nor answer quality is held constant.],
  focus: (4, 6, 7),
)

We balance all Python files, including tests, into three groups by token
count. The two largest together set the cap. A BM25-style lexical score
ranks 48-line chunks spaced 40 lines apart, including paths and split
identifiers. The best eight chunks vote by score for groups; a whole file
inherits its best chunk’s rank. Greedy packing skips files that do not fit.
One ranked window beats the triangle on 15 questions and loses on seven;
83 are covered by both, five by neither.

#pagebreak()
= Where the second window earns its keep

Call the first ranked window $A$. Put every omitted file in $B$, then fill
the remaining space in $B$ with the best files from $A$. Merely sending the
omitted files separately leaves the score at 98. Repeating selected files
raises it to 105. The gain of seven questions comes from _overlap_, even
though the union of the two windows is identical in the two cases.

The first window consumes 11.83 million source tokens over 110 questions.
The second adds 11.79 million, of which 5.87 million repeat. The balanced
triangle uses 35.49 million. A third ranked window, giving priority to files
exclusive to either of the first two, adds just two covered questions.

#lead[Closing the gaps.] The only pairs still missing consist of one file in
$A without B$ and one in $B without A$. A single third prompt can close
every gap by taking their union, the symmetric difference. But indivisible
files make that set too large on 67 of 110 questions. Falling back to the
balanced triangle there yields 95 colocations in total. Allowing 1% more space
on the third window lets the set fit in 106 cases and raises the total to 105.

Why can three views score below two? The strict fallback replaces _both_
ranked windows as well as the third. It restores the pair guarantee at the
expense of useful clusters. Keeping the first two and filling the third as
well as possible gives the 107 in Table 3 but relinquishes that guarantee.

#drawing(114, [At a tight fixed budget, small chunks can fit when whole files cannot. Values count questions with all resolved citations in one prompt, out of 110. The two ranking methods use the same lexical signal.],
  alt: "Whole files versus chunks at 4,096 tokens: 14 versus 23; at 16,384: 52 versus 45; at 32,768: 66 versus 60.")[
  #mark(0, 3, 80, "Token cap", pos: left, weight: "semibold", color: quiet)
  #let point(x, y, col) = if col == sea {
    dot(x, y, 4, sea)
  } else {
    bar(x - 3.7, y - 3.7, 7.4, 7.4, rust)
  }
  #for (x, txt, col) in ((137,"Whole files",sea),(269,"48-line chunks",rust)) {
    point(x,6,col)
    mark(x+8,2,109,txt,pos:left,color:col,weight:"semibold")
  }
  #for (i, name, a, b) in ((0,"4,096",14,23),(1,"16,384",52,45),(2,"32,768",66,60)) {
    let y = 34 + i*31
    mark(0, y - 4, 49, name, pos: left, weight: "semibold", size: 11)
    seg(68,y,398,y,color:rule,thick:.5)
    for (n, col) in ((a,sea),(b,rust)) {
      let x = 68 + n*3
      let off = if n == calc.min(a,b) { -28 } else { 7 }
      point(x,y,col)
      bar(x+off, y - 5, 21, 10, white)
      mark(x+off, y - 4, 21, str(n), color: col, weight: "bold", size: 11)
    }
  }
]

At 4,096 tokens, ranked chunks beat whole files by nine questions. At
16,384 the ordering flips. The large-window result is therefore a poor basis
for choosing a retriever for a small budget. Nor can it establish that
uncited code is dispensable: the reference may omit decisive context or
cite incidental details. The 30 questions with no resolvable citation could
have a different structure altogether.

#pagebreak()
= Six blind reviews of a cancellation change

What does a model do with the extra evidence? We gave six independent
GPT-6.3 Astra Max workers a benchmark fork of Cal.com PR 7232 #c(8). It
changes how scheduled reminders are handled when a booking is cancelled or
rescheduled. Each worker saw the full patch and paths, plus its assigned
numbered files. None saw the reference findings or the other reports.

We numbered the ten files from zero in diff order. Group A contained
0, 1 and 5; B contained 2, 6, 7 and 8; C contained 3, 4 and 9. The six views
were patch only, full, AB, AC, BC and C. Each worker made one parallel read
round and returned at most six functional findings. We manually labelled
topics, then combined reports by taking the union of those labels.

#data((1fr, auto, auto, auto, auto, auto),
  ("Evidence", "Matches", "Notes", "Topics", "Span", "USD"),
  (
    ("Patch only", "2/3", "6", "6", "24.10 s", "0.127"),
    ("All ten files", "2/3", "6", "6", "39.14 s", "0.739"),
    ("AB and C", "2/3", "12", "6", "36.61 s", "0.880"),
    ("AB, AC and BC", "2/3", "18", "7", "36.62 s", "1.598"),
  ),
  [Live pilot. Matches count reference topics, not validated defects. The two combinations reuse AB. Span covers the first worker request through the last streamed answer, excluding orchestration and manual aggregation.],
)

Every worker flagged an unawaited cleanup operation and stale records on
immediate cancellation. None flagged the nullable field. Even that third
reference merits scrutiny: the predicate shown selects `true`. Six unanimous
misses need not mean six identical reasoning failures.

#lead[One finding outside the key.] Only the full and BC workers raised a
client-configuration concern. In the pinned SendGrid packages the mail
service constructs its own client; the client package exports a different
instance #c(9, 10). Setting credentials on one need not configure the other.
That supports the concern for an independently initialised handler, without
demonstrating a production failure. The patch-only worker raised an ordering
concern instead. Equal scores concealed different reports.

In fact the 18 notes from the triangle collapse to the union of the topics in
the full and patch-only reports. That seventh topic is the entire observed
increase in breadth. The pilot supplies no precision estimate for it.

We price both calls from observed usage at \$10 per million fresh tokens
assuming writes, \$0.40 per million reads and \$40 per million generated,
including reasoning #c(11). This single pilot tests evidence placement on
Astra. It does not test the fused format or Haiku’s price step.

#pagebreak()
= The decision before dispatch

The first purchase should be a better representation. On this workload,
sparse numbering and full-context diffs save an estimated 39 cents per 50
reviews. The entire additional saving from pair-cover designs is under eight
cents. A 5% shift down or up in estimated token lengths moves the pair-menu
total from \$0.514 to \$0.559. A count made on the exact request matters more
than a finer estimate of an average file’s length.

The two datasets serve different purposes. The cost calculation uses review
prompts capped by a provider price. The evidence calculation uses questions
and a repository-specific cap. Applying the 98/110 score to the eight large
reviews would combine different tasks, different limits and different notions
of success.

The next decision depends on the question. For a known query, rank likely
evidence first. A second view should connect omitted files to plausible
partners. For a general review without a useful query, buy the all-pairs
guarantee only if the cost of separating a pair warrants it. The guarantee
is silent about chains of three files. Even a perfect pair design can give
three workers different fragments of the right explanation.

#lead[An experiment that could change the recommendation.] Stratify changes
by actual token count after recoding. For those still above the threshold,
compare compact full context, disjoint groups, query-ranked overlap and a
verified pair cover. Blind judges to the format. Label dependencies before
scoring: local, two-file or longer. Use the same model and effort, count all
merges, redo attempts and human triage, and check non-reference findings.
The outcome should be correctly diagnosed defects per dollar at a common
false-alarm budget. A count of co-present lines cannot supply that outcome.

#sources((
  ("https://platform.claude.com/docs/en/about-claude/pricing#long-context-pricing", [Anthropic. _Pricing._ Claude Haiku 5.5, long-context pricing and cache rates. December 2026.]),
  ("https://github.com/ironbee-ai/code-review-benchmarks/tree/d7300e86b568dad527f501f50510ab5bdbff3bb5", [IronBee. _Code review benchmarks._ Public runs and benchmark forks, revision `d7300e8`.]),
  ("https://git-scm.com/docs/git-diff", [Git. _git-diff._ Unified context and patch representation. Reference manual.]),
  ("https://platform.claude.com/docs/en/build-with-claude/token-counting", [Anthropic. _Token counting._ Claude API guide to counting messages before dispatch.]),
  ("https://platform.claude.com/docs/en/build-with-claude/prompt-caching", [Anthropic. _Prompt caching._ Cache breakpoints and availability on parallel requests.]),
  ("https://github.com/ScalingIntelligence/proactive-compute/tree/f594a22b55ef5303ab68ff19399a573d2345dda7", [_Scaling Proactive Compute: When Agents Anticipate the Task._ SWE-QA-Pro corpus manifest and question release, revision `f594a22` (2026).]),
  ("https://arxiv.org/abs/2603.16124", [_SWE-QA-Pro: A Representative Benchmark and Scalable Training Recipe for Repository-Level Code Understanding._ arXiv:2603.16124 (2026).]),
  ("https://github.com/calcom/cal.com/pull/7232", [Cal.com. _Workflow reminders for cancelled and rescheduled bookings._ Pull request 7232.]),
  ("https://unpkg.com/@sendgrid/mail@7.7.0/src/classes/mail-service.js", [SendGrid. _Mail service constructor._ Node.js mail package, version 7.7.0.]),
  ("https://unpkg.com/@sendgrid/client@7.7.0/src/client.js", [SendGrid. _Exported client instance._ Node.js client package, version 7.7.0.]),
  ("https://developers.openai.com/api/docs/pricing", [OpenAI. _API pricing._ GPT-6.3 Astra short-context text rates. December 2026.]),
))
