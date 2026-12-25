#import "theme.typ": *
#let title = "One missing import"
#show: paper.with("06", "One missing import", title)
#let ledger(columns, head, ..cells) = (columns,head,cells.pos().chunks(columns.len()))
#let panel(caption, items) = data(..items,caption)

#opening(title, [When repeating evidence beats seeing more code])[
  A second prompt buys new code and sometimes repeats the most relevant
  parts of the first. Which purchase matters? At a fixed 32,768-token
  allowance, repetition was necessary for six of seven gains in citation
  coverage on 110 repository questions. A differently rendered second view
  did better, yet one wider prompt beat both. In four small cases chosen to
  favour repetition, an overlapping reader got every fact right. A simpler
  alternative reached the same result by following one explicit import.
  Even perfect detection of missing evidence can trigger too many requests.
]

= The fox gets the link

An old version of MkDocs parses a table of contents one line at a time.
Give it a line with two links, `Red` and `Fox`, pointing to different places.
The parser keeps appending to one title but overwrites the attributes with
each opening tag. The first item is called `RedFox`. Its URL belongs to the
fox. A reader who has the parser can establish both facts. To identify the
standard-library class it inherits on Python 3, the reader needs to follow
one import into a compatibility module.

One way to fill that gap is to give a second reader both files. Another
is to let the first reader open the missing module. These operations might
yield identical answers. Their bills look nothing alike.

We study a proposed extension to the working context of a hosted coding
model. Two requests share an identical prefix containing likely evidence.
The first adds the next most relevant code; the second adds code the first
could not fit. Repetition is intentional: it can place the two sides of a
dependency in front of the same reader. But the second request also buys
new code. How much of the benefit is due to repetition itself?

#drawing(76, [The deletion test. Keep the new tail fixed. If the second reader
still has every cited line after deleting the copy, the copy cannot explain
the gain. A separate control spends the freed space on more code.],
  alt:"The second window shares an initial block with the first. Only that block is deleted in the diagnostic.")[
  #for (i,name) in ("First reader","Second reader","Delete copy").enumerate() {
    let y=25*i
    mark(0,y+7,88,name,pos:left,weight:"semibold")
    bar(92,y,156,21,if i==2 {pale} else {sea})
    mark(92,y+7,156,if i==2 {"Empty"} else {"Shared prefix"},color:if i==2 {quiet} else {white})
    bar(252,y,156,21,if i==0 {mist} else {sand})
    mark(252,y+7,156,if i==0 {"First tail"} else {"New tail"},color:if i==0 {sea} else {rust})
  }
]

#pagebreak()
= Fix the first window

The central distinction is between *having* a line somewhere and *putting
it beside* another line. Even the second is a property of a prompt. A
short, deliberately favourable experiment at the end of this paper asks
what a reader actually returns.

We use the 14 Python snapshots pinned by Scaling Proactive Compute for
SWE-QA-Pro #c(1,2). Of 140 questions, 110 have at least one reference
to a Python file and an in-range line that resolves uniquely. We count 561
distinct locations within questions. For a cited range we take its starting
line. We select code from the question alone. Reference answers enter only
when measuring coverage and selecting diagnostic cases.

For question $i$, let $R_i$ be its cited locations. Let $A$ be the first
view, $P subset.eq A$ the repeated prefix and $B$ the new tail. For brevity
a view denotes the source lines it contains. The second view is $P union B$.
The copy is necessary for a new complete view precisely when

$ R_i subset.eq (P union B), quad R_i subset.not.eq A, quad R_i subset.not.eq B. $

The test credits nothing for delivering one cited line to each of two
readers. That is conservative for a good merger and generous to a reader
who sees everything but struggles to use it. Nor is a citation always
necessary. A test can demonstrate behaviour as clearly as an implementation.
Other audits of code retrieval also find relevant alternatives missing from
benchmark labels #c(3).

== Packing rule

Split each Python file into 48-line passages, advancing 40 lines at a
time. A BM25-style score uses the path and text, keeping identifiers intact
and also splitting snake and camel case. At the first hit for a file
costing at most a quarter of the source allowance, offer the whole file
instead of individual passages. In rank order, take each item that fits.
This mixed rule avoids sending a long file on the strength of one match.

Hold the first view fixed. Copy its longest whole-item prefix fitting half
the allowance, then take previously unselected items in rank order.
If there is nothing new, omit the second call. The zero-copy control gets
the entire allowance for unselected items. It can still share lines where
adjacent passages overlap. All budgets use `o200k_base` estimates including
path and range headers. Here 32k means 32,768 source tokens, a budget
choice rather than a provider limit.

#pagebreak()
= Six cases where the copy mattered

At 32k, the first window held all cited lines for 68 questions. Of the 42
remaining questions, the second window completed seven. Delete its repeated
prefix and only one of those seven survives. Even refilling the freed space
with new items recovers none of the other six. This is a measurable effect
of repeating material, conditional on the ranking and budget.

#panel([Questions with a complete view, out of 110. “Either” requires
one reader to have everything. “Pooled” allows lines to be scattered.
The rightmost column counts only gains that fail the deletion test.],
ledger((1fr,auto,auto,auto),([32k per reader],[Either],[Pooled],[Need copy]),
  [First only],[68],[68],[—],
  [Two, no copied items],[69],[82],[0],
  [Two, half-prefix target],[*75*],[79],[*6*]))

Repetition helps colocation while reducing total reach. A hypothetical
merger able to combine evidence perfectly could prefer the disjoint
schedule, 82 to 79. One larger request containing the exact two-view
material without repeated items reaches 79 by construction. It consumes
5.04 million source tokens across the sample, against 6.37 million in the
two prompts. The largest such combined packet is 55,537 tokens.

== Give the second reader a different edition

An alternative is to rank the same repository but give the second reader
a stripped implementation view. Keep the original ranking. Drop common
test, example, documentation and benchmark paths. Blank comment-only lines
and standalone docstrings where the Python syntax tree permits. Preserve
offsets and admit whole files using their new sizes. If parsing fails,
retain the original file. Give no credit for a citation whose text was
removed. This display format is unsuitable as executable source.

Alone the stripped view scores 66, two fewer than the original. Yet the
two agree on only 52 successes. Sixteen are unique to the original and
fourteen unique to the stripped view. Together they reach *82*. The
important property of a second representation is where it succeeds when
the first fails.

#pagebreak()
= The single reader gets the same allowance

A fair alternative often has more space than either of the two small
requests. We give one reader the sum of the source tokens actually used by
the original and stripped views for each question. We rerun the original
packer at that allowance, including its quarter-window rule. It can leave
space unused. It still pays for only one answer.

#panel([Complete views per 110 questions. The first three strategies
respect the stated limit per reader. The last has one larger window at the
combined source allowance of the different-edition pair.],ledger(
  (1fr,auto,auto,auto,auto),([Cap],[First],[Half copy],[Two editions],[One wider]),
  [4k],[25],[27],[31],[30],
  [8k],[30],[36],[48],[48],
  [16k],[50],[57],[66],[68],
  [*32k*],[*68*],[*75*],[*82*],[*86*],
  [64k],[85],[89],[97],[100]))

At 32k the wider reader gains five questions over the different editions
and loses one. The original pair of editions is more useful under a hard
limit. When a larger request fits at the same rate, it deserves the first
trial. The comparison can change at a price boundary or if a longer prompt
makes otherwise available facts harder to use.

The 32k result holds across several overlap settings. Across three units
(passages, whole files and mixed) and five target shares (0, ⅛, ¼, ½ and
¾), the best copied pair reaches 75. The different editions win eight
cases and lose one against that mixed half-prefix pair. Five repositories
improve, eight tie and one declines. The pooled gain of 6.4 percentage
points has a descriptive 95% interval of 0.8 to 14.8 points, resampling
whole repositories in pairs 5,000 times.

These are exploratory comparisons on the same questions that motivated
the designs. The interval does not adjust for trying multiple designs.
Nine questions have only one citation. The repository-relative budgets in
the earlier window study answer a different question; they often let the
two prompts cover an entire checkout.

#pagebreak()
= Knowing that something is missing is not enough

Suppose the first pass costs $C$ and succeeds on $h$ questions. Additional
requests costing $D$ rescue $g$ more. If we score a complete view as a
success and assume no regressions, cost per success improves only if

$ (C+D)/(h+g) < C/h quad arrow.r.double quad D < C dot g/h. $

For the 32k mixed pair, the first pass costs \$32.34 at the illustrative
rates below. Seven extra complete views on top of 68 buy at most *\$3.33*
of additional spend. A perfect detector of missing evidence would ask for
42 more windows. Even with advance knowledge of which prefixes to cache,
that costs \$9.77. A useful detector must anticipate which omissions the
*next* window can repair.

#panel([Extra spend across 110 questions. “Early” knows the selected set
before writing the first prefix. “Late” pays to mark every eligible prefix
and selects after the first response. All three policies recover the same
seven gains by assumption.],ledger((1fr,auto,auto,auto,auto),
  ([Dispatch rule],[Calls],[Early],[Late],[No cache]),
  [Any new material],[90],[\$20.85],[\$20.85],[\$27.62],
  [Every first miss],[42],[\$9.77],[\$11.19],[\$12.89],
  [Only eventual gains],[7],[\$1.63],[\$4.07],[\$2.15]))

Even if an oracle identifies exactly the seven beneficiaries *after* the
first response, marking every eligible prefix up front loses money here.
Leaving all inputs uncached beats that policy. At a 5% rewrite probability
a shared token saves 7.12 dollars per million on the second read but costs
two extra dollars per million on the first write. For a single optional
reuse the write needs a reuse probability above $2/7.12 approx 28.1%$.
This threshold concerns only that prefix, not the value of another answer.

The scenario uses Astra short rates per million tokens: \$8 input, \$10
write, \$0.40 hit and \$40 generation #c(4). Each request adds 512
input and 1,024 generated tokens. Prefixes below 1,024 get no discount;
others round down to multiples of 128. No merge, queue, retry or
verification fee is charged. These are favourable assumptions about
additional calls, and the outcome is evidence availability.

#pagebreak()
= A blind check on four small programs

We deliberately chose four cases where deleting the prefix broke citation
coverage. We then wrote three checkable fields per case using the pinned
source. These are new diagnostic questions, not benchmark answers. Each
of six fresh GPT-6.3 Astra Max workers saw the same four probes in one
batch, read its assigned packet in one parallel round, and returned JSON.
Absent evidence called for `null`. No worker saw the keys or other replies.

The probes ask how a PyBryt tracing callback affects a complexity sample,
how MkDocs handles the two links, which modules and dependency floors a
Frictionless server uses, and how Pint rewrites and evaluates a caret.
The first three use whole files at 4k, 4k and 8k. Pint uses mixed units
at 16k. The original benchmark questions determine the initial rankings.
One control ranks passages using the more specific fact probes directly.

#panel([One run per packet, four cases and twelve fields per row.
Abstain on conflicting values; keep the sole non-null value otherwise.
The pair rows reuse the first worker. Dollar figures reprice recorded
model usage, including tool calls.],ledger((1fr,auto,auto,auto),
  ([Packet or policy],[Fields],[Cases],[Est. cost]),
  [First view],[7],[0],[\$0.469],
  [First + disjoint],[10],[2],[\$0.929],
  [First + overlapping],[11],[3],[\$0.935],
  [Overlapping view on its own],[12],[4],[\$0.465],
  [One deduplicated union],[12],[4],[\$0.713],
  [Stripped implementation view],[11],[3],[\$0.537],
  [Rank on probe text],[11],[3],[\$0.465],
  [Rank on probe + one lookup],[*12*],[*4*],[*\$0.517*]))

The first worker reported zero calls during PyBryt’s complexity block. The
callback actually logs a call before it checks whether tracking is disabled.
The overlapping reader saw both sides and returned one. Combining the
answers conservatively lost that field. Preferring the second answer would
win on this particular disagreement, a choice made easy by seeing the key.

#pagebreak()
= What the cheap lookup bought

The probe-ranked reader left just one field blank: the MkDocs parent
class. Given permission to follow a single explicit reference, it opened
the 42-line compatibility module and supplied `html.parser.HTMLParser`.
The follow-up added about five cents. It also introduced a serial step:
17.58 seconds for the first round and 6.48 for the follow-up, excluding the
gap between them. The one wider packet took 23.36 seconds. One measurement
cannot distinguish those times reliably.

There were two model calls per worker and two more for the lookup. We
verified the read lists and checked for truncation. Estimated charges treat
all fresh inputs as writes, apply the recorded cache reads, and include
reported reasoning tokens. No cross-worker source hits were arranged.
These rates differ from the preassembled-prompt scenario. The fact probes
contain more specific search terms than the original questions. That
advantage is deliberate in a practical control but rules out attributing
the difference to packing alone.

Repomix already supports selective file compression #c(5). TreeRA
studies the other extreme, actively exploring alternatives. Its full
configuration averages 1,117 seconds against 275 for the base repair agent
on 499 SWE-bench Verified instances #c(6). That is a different task,
but it illustrates why the cost of navigation belongs in the comparison.

== A way to isolate the effect

Take four groups of files, A through D. With six calls we can repeat the
same partition AB and CD three times. Or we can use AB, CD, AC, BD, AD and
BC once each. Both schedules show every group three times. Only the second
brings every pair together. Alternate the order within each pair and
share the initial AB and CD results. That controls exposure while changing
which files a single reader can connect.

The next trial should fix the actual user question across arms and permit
one targeted read in every arm. Use unseen repositories and hidden
functional checks. Compare one larger prompt, two differently rendered
prompts and an explicit follow-up on a missing dependency. Count every
response, disagreement and failed retry. The strongest reason to buy a
second view is a hard context or price limit coupled to an identifiable
gap that a cheap source lookup cannot close.

#pagebreak()
= What counted as a correct answer?

Each field uses an exact value from a pinned source snapshot. In PyBryt the
block starts at counter 40. Three eligible callbacks raise it to 43. The
collector logs one call. A second result at the same input size replaces
the earlier nine-step observation, so the fitter receives 3 #c(7).

MkDocs uses `html.parser.HTMLParser` on Python 3. In the two-link example it
keeps `RedFox` and the second URL, `#y` #c(8). The Frictionless
server asks for `flask`, then `gunicorn.app.base`. The declared requirements
are `gunicorn>=20.0` followed by `flask>=1.1` #c(9). In Pint the string
`m^2` becomes `m**2`. The resulting operator has priority 3 and maps to
`_power` #c(10).

These probes reward tracing a small number of relationships exactly.
They do not test diagnosis, code synthesis or how the model handles a
misleading statement in the question. In particular, the twelve fields are
not independent trials. The next paper turns to patches run against tests.

#sources((
  ("https://arxiv.org/abs/2603.16124",[S. Cai et al. _SWE-QA-Pro._ arXiv:2603.16124, 2026.]),
  ("https://github.com/ScalingIntelligence/proactive-compute/tree/f594a22b55ef5303ab68ff19399a573d2345dda7",[S. Talaei et al. _Scaling Proactive Compute._ Pinned corpus and questions, revision f594a22. Dataset and repository rights remain with their authors.]),
  ("https://arxiv.org/abs/2612.33656",[M. Ivanova et al. _Hidden Positives: Why Code Retrieval Benchmarks Underestimate Model Quality._ December 2026.]),
  ("https://developers.openai.com/api/docs/pricing",[OpenAI. _API pricing._ Rates used on 25 December 2026.]),
  ("https://github.com/yamadashy/repomix/blob/v1.19.0/src/core/file/fileProcessContent.ts#L32-L55",[Repomix 1.19.0. File processing, lines 32–55. November 2026.]),
  ("https://arxiv.org/html/2612.38524v1",[J. Song et al. _Beyond Linear Exploration: Tree-Guided Code Retrieval for Automated Program Repair._ Table VII, December 2026.]),
  ("https://github.com/microsoft/pybryt/blob/4506ddccd82b3a3a4ca517ca586266b18f47a7a0/pybryt/execution/tracing.py#L86-L100",[PyBryt 4506ddc. Tracing callback, lines 86–100.]),
  ("https://github.com/mkdocs/mkdocs/blob/74d3191e419b7cb79fe66f700119ead3365f70d0/mkdocs/toc.py#L53-L95",[MkDocs 74d3191. Table-of-contents parser, lines 53–95.]),
  ("https://github.com/frictionlessdata/frictionless-py/blob/72e1391b41094678e97c1a3e386703f6e193c96d/setup.py#L53",[Frictionless 72e1391. Server dependencies, line 53.]),
  ("https://github.com/hgrecco/pint/blob/5bdf0109576b423823fd67fd5eaabe0ce4d02fc6/pint/pint_eval.py#L16-L51",[Pint 5bdf010. Operator priorities and dispatch, lines 16–51.]),
))
