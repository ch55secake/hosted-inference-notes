#import "theme.typ": *
#let title = "The price of a passing patch"
#show: paper.with("07", "A passing patch", title)

#opening(title, [Changing the view, widening it, or adding evidence])[
  Does a second look at the repository change which repairs pass?
  We reanalyse public DeepSeek responses and test reports from two
  experiments. Among 354 tasks with partially overlapping views, retrying
  with a different view recovered seven repairs. Widening recovered seven
  too. A more encouraging result comes from changing the information in
  one prompt. With edit locations supplied, repository-graph evidence
  raised resolutions from 227 to 253 out of 411. Two control insertions
  reached 226 and 225. At four input tokens per output token in price,
  the estimated model cost per pass still rose by a factor of 2.21.
  Retrying only empty edits gives a cheaper middle ground. Even then,
  the order in which we buy the two prompts changes 17 net outcomes.
]

= The patch nobody would have asked for

A second view of a codebase produced 23 passing repairs where the first
view failed. The tempting conclusion is to ask for the second view
whenever something goes wrong. But what can the caller see? Only seven
of those 23 successes followed a first answer from which the editor
could extract no patch. In another fifteen, both answers produced
testable patches and neither ran out of output tokens.

The difference matters when the tests that decide the benchmark are
hidden. Detecting the absence of a patch is cheap. Recognising that a
plausible patch is wrong can require a second investigation. An estimate
that always chooses the passing answer quietly gives the caller much
of the information it was paying to discover.

We study this gap using the 25 December snapshot of _Beyond Localization_
by Yang and colleagues #c(1). The original researchers ran the models
and the tests. We pair the saved answers, reconstruct retry policies,
and put a price on their extra work. We then ask a different question:
if a second view has useful material, can we put that material into the
first request instead?

#pagebreak()
= What changed between the requests?

The release screens 413 tasks from SWE-bench Lite and Verified across
twelve Python repositories. The two analyses below overlap in tasks.
They use different editing interfaces and should not be pooled. In the
first we compare three collections of functions shown to the same
hosted DeepSeek model #c(1,2).

#drawing(122,[A schematic example with one target function. Each square
is a function body, not a fixed number of tokens. The alternative drops
some bodies and adds others. The wider request contains the starter set,
although it can reorder the functions.],
  alt:"The starter has a target and five other functions. The alternate view shares three of these six; the wide view adds ten.")[
  #for (i,(name,items)) in (
    ("Starter", (0,1,2,3,4,5)),
    ("Alternative", (0,2,4,8,10)),
    ("Wider", range(16)),
  ).enumerate() {
    let y=4+29*i
    mark(0,y+6,76,name,pos:left,weight:"semibold")
    for n in items {
      let x=81+n*20
      bar(x,y,17,19,if n == 0 {rust} else if n < 6 {sea} else {mist})
      mark(x,y+6,17,if n == 0 {"T"} else {str(n)},color:if n < 6 {white} else {sea},size:9)
    }
  }
  #for (x,col,name) in ((1,rust,"Developer target"),(132,sea,"Other starter code"),(281,mist,"Additional code")) {
    bar(x,101,10,10,col)
    mark(x+15,102,108,name,pos:left,color:quiet)
  }
]

The *starter* contains the functions changed in the developer patch,
plus five others. The *wider* prompt adds ten functions. The *alternative*
uses the five highest BM25 matches from a pool containing the target
functions plus twenty others. No target is guaranteed to survive that
last filter. All three pools use knowledge of the developer solution.
They let us study how a reader uses selected evidence, not whether a
deployed retriever can find the right starting point.

We match functions on path, qualified name and source text, retaining
multiplicity and ignoring position identifiers and trailing newlines.
We require the surrounding instructions and issue to agree. Of 413
starter–alternative pairs, 55 share no functions and four contain all
five alternative functions in the starter. The remaining *354* have one
to four common functions and unique code on both sides.

Across the full five-condition archive, including two ordering controls,
we matched 2,029 responses to their API records and 1,694 extracted
patches to test reports #c(7). A passing patch fixes the required failing
tests and preserves the passing tests. All 335 empty patches count as
failures. The model was DeepSeek-V4.1-Flash-1017, temperature zero,
thinking disabled, with an 8,192-token output cap.

#pagebreak()
= When to ask again

The first retry rule keeps any extracted patch. Only an empty or rejected
edit triggers another call, before the tests run. The second rule buys
both answers and counts a resolution whenever either passes. This is an
upper bound on selecting between the saved patches, not a working
selector or a limit on a newly synthesised repair.

#data((1fr,auto,auto,auto,auto),
  ([Policy],[Passes],[Calls],[USD],[Test s]),(
    ([Starter],[217],[354],[0.513],[4,145]),
    ([Alternative],[187],[354],[0.658],[3,875]),
    ([Wider],[211],[354],[0.683],[4,678]),
    ([Retry with alternative],[224],[392],[0.662],[4,268]),
    ([Retry with wider],[224],[392],[0.676],[4,321]),
    ([Best of starter and alternative],[240],[708],[1.171],[8,021]),
    ([Best of starter and wider],[243],[708],[1.196],[8,823]),
  ), [Resolutions out of 354. Model costs reprice recorded API usage at
  \$0.15 per million inputs and \$0.60 per million outputs. Test seconds
  sum recorded wall times; they are neither model latency nor bills.],
  focus:(1,4,5), size:10.25pt)

Among 38 starter failures to extract a patch, the two retries rescued
four tasks in common and three different tasks each. Both reach 224.
Subtracting the alternative from widening gives a difference of zero
percentage points, with a descriptive 95% interval from −2.33 to +0.85.
We resampled the twelve repositories together with all their issues,
10,000 times, weighting each task equally within each draw. On all 413
tasks both retries reach 257 against 250 for the starter.

Even perfect selection between the starter and alternative costs
$(1.171/240)/(0.513/217) approx 2.07$ times as much per resolution as
the starter alone, excluding the work of choosing. The prices in this
table are an off-peak, cold-input scenario #c(3). Repricing recorded hits
at \$0.003 per million puts the alternative and wider retries at \$0.635
and \$0.648 respectively. Historical invoices and model times are unknown.

#pagebreak()
= A different answer is weak evidence

The alternative repaired 23 of the starter’s 137 failures. All 23 came
from the 102 cases where the alternative also contained every developer
target. It recovered none of the 35 remaining cases. Conversely, the
starter rescued 36 cases in which the alternative omitted a target.
In 29 of those, the alternative already named every target *file*.
Knowing the file is not the same as reading the function body.

This is a retrospective association. Harder tasks may have more targets,
and the editor limits editable paths to the files shown #c(4). Fourteen
tasks in the incomplete-target group passed with the alternative alone
as a policy. The observation is about *additional* wins over the starter,
not a rule that an omitted function makes repair impossible.

== Hold the code fixed

In another part of the same release, each prompt contains the developer
targets and twenty other functions. One order puts the targets at the
front. A second places them at the back. We remove 36 tasks with reused
responses, leaving 377 with fresh replies to both orders.

#data((1fr,auto,auto),([Targets first],[Last passes],[Last fails]),(
  ([Pass],[199],[27]),
  ([Fail],[15],[136]),
),[The same code, in a different order. Forty-two outcomes disagree. The
target-first prompt passes 226 cases and the target-last prompt 214.],
focus:(1,))

Retrying an empty first-order edit with the other order gives 233
resolutions, seven more, without adding a single function. This is a
different sample and prompt size. It demonstrates why a complementary
success is insufficient to identify the value of new evidence. With no
same-order repeat we cannot separate order sensitivity from run-to-run
variation, even at nominal temperature zero.

There is a cleaner comparison available. Keep the original edit locations
and supply relevant information, a placeholder or unrelated information
in the same part of the prompt. If content matters, those controls should
part company.

#pagebreak()
= The content of the extra context matters

The second experiment changes the Agentless prompt, with the developer
edit locations supplied in every condition #c(5). The KGCompass packet
adds issue-specific material derived from a repository graph. A filler
packet inserts repeated generic language. A third packet supplies
material from another issue. We verified that removing the insertion
and its accompanying format reminder recovers the original prompt on
all 411 tasks. These are controls for adding text, not exact matches in
length or composition.

#data((1fr,auto,auto,auto,auto),
  ([Added material],[Passes],[Inputs],[Outputs],[Test s]),(
    ([None],[227],[584,493],[846,563],[4,133]),
    ([Graph packet],[253],[6,940,198],[712,821],[5,114]),
    ([Filler],[226],[6,557,164],[722,515],[4,804]),
    ([Other issue],[225],[6,970,724],[879,187],[4,781]),
  ),[Recorded pass counts and summed test times. Tokens are estimates
  from re-encoding the saved prompt and response text with the public
  DeepSeek-V4-Flash tokenizer #c(6). One filler test timed out and counts as
  unresolved. No model weights were used.],focus:(2,))

The raw pass counts are the authors’ Table 9. Pairing the results exposes
what the difference of 26 conceals. Relative to no insertion, the graph
packet won 55 tasks and lost 29. Its net gain is 6.33 percentage points
(paired repository bootstrap, 95% interval 1.05 to 9.51). Leaving out any
one repository produces gains between 4.50 and 6.87 points. Relative to
filler the graph packet wins 52 and loses 25; against another issue it
wins 50 and loses 22.

There is an encouraging change in generation: adding relevant material
reduces the estimated answer volume by 15.8%. Yet filler also shortens
answers, without a comparable increase in repairs. The reported effect
belongs to the supplied packet as a whole. We cannot identify which
graph edges or repeated issue details did the useful work.

#pagebreak()
= How small must the evidence become?

Let $I$ and $O$ be total input and output tokens, $r$ the price of an
output token in input-token units, and $f=253/227$ the ratio of passing
repairs. Use subscript 0 for the starting prompt and 1 for graph evidence.
With the same rate for every input, the larger prompt wins on model cost
per passing repair only if

$ I_1 + r O_1 < f (I_0 + r O_0). $

The observed lengths require $r > 27.26$ approximately. At $r=4$, the
model cost per pass rises from 0.262 to 0.581 US cents. Re-encoding with
`o200k_base` instead gives the same ratio to two decimals, *2.21*.
Neither tokenizer reconstructs a vendor invoice. We exclude chat framing,
graph construction and any earlier localisation calls.

Now hold the outputs and resolutions fixed and charge only a fraction
$q$ of the additional evidence tokens. This could represent a cheaper
read, or an equally useful shorter representation. The ceiling is

$ q < (f (I_0 + 4 O_0) - I_0 - 4 O_1)/(I_1 - I_0) approx 0.156. $

#drawing(77, [The average graph insertion adds approximately 15,464 tokens.
At full input rates the break-even allowance is about 2,408. It is a
target for a new experiment, not evidence that shortening preserves the
26 additional repairs.],alt:"A scale diagram shows the break-even packet is about one sixth of the original insertion.")[
  #mark(0,5,150,"Added tokens per task",pos:left,weight:"semibold")
  #mark(260,5,147,"15,464",pos:right,color:quiet,weight:"semibold")
  #bar(0,23,408,16,pale)
  #bar(0,23,408*0.15573,16,sea)
  #seg(408*0.15573,20,408*0.15573,50,color:rust,thick:1.3)
  #mark(0,56,200,"2,408 at break-even",pos:left,color:sea,weight:"semibold")
  #mark(200,56,207,"84.4% would have to go",pos:right,color:rust)
]

The packet contains issue-specific text. Treating that text as already
cached across unrelated tasks is unjustified. A compact packet of
original lines around a dependency, with its caller and a discriminating
test, is a more direct candidate to measure against the full insertion.

#pagebreak()
= When an expensive prompt is cheaper

A repair attempt also consumes work common to both paths. Let $L$ be
that fixed cost per task, $N=411$ and $C_j$ the total variable cost in
arm $j$. If every task pays the same $L$, the graph packet has lower
total cost per resolution when

$ L > (C_1 - f C_0)/(N (f-1)). $

At the illustrative cold prices, the model totals are \$0.596 and
\$1.469. The crossover is just *1.71 cents per task*. At two cents of
shared work the starting prompt costs 3.88 cents per resolution and
the graph prompt 3.83. This reversal assumes graph preparation itself
is free. Any preparation specific to the graph belongs in $C_1$, not $L$.

#drawing(139,[Break-even shared cost as a function of the price of one
occupied test-worker hour. Each arm is charged its own measured sum of
test times. The schedule ignores queueing, overlap and minimum billing.],
alt:"The common cost needed for the graph to win rises from 1.71 cents at free testing to 3.21 cents at five dollars per worker hour.")[
  #mark(0,0,408,"Required common spend per task  ·  US cents",pos:left,weight:"semibold")
  #for y in (1,2,3,4) {
    let h=112-22*y
    seg(22,h,392,h,color:rule,thick:.45)
    mark(0,h - 4,15,str(y),pos:right,color:quiet)
  }
  #for i in range(6) {
    let x=24 + i*73
    let point(n)=112 - 22*(1.709809 + .299163*n)
    if i>0 {seg(x - 73,point(i - 1),x,point(i),color:sea,thick:1.6)}
    dot(x,point(i),2.7,sea)
    mark(x - 12,102,24,"$"+str(i),color:quiet)
  }
  #mark(28,51,53,"1.71¢",pos:left,color:sea,weight:"semibold")
  #mark(312,25,73,"3.21¢",pos:right,color:sea,weight:"semibold")
  #mark(0,122,408,"Cost per occupied worker hour",color:quiet)
]

At one dollar per test-worker hour, the crossover is 2.01 cents. The
graph arm consumed 980 more test seconds in total. Counted at that rate,
the twenty-six additional passing repairs cost 4.41 cents each in extra
model and test work. The corresponding model-only figure is 3.36 cents.
This marginal calculation answers a different question from average
cost per resolution: what is another solved issue worth?

#pagebreak()
= Which prompt should go first?

The two single-prompt curves cross at 1.71 cents. But a caller has
another option. Start with one prompt, then buy the other only if the
editor extracted no patch. We replay both orders. The retry starts
from the same issue and checkout, without the failed answer. We spend
nothing on a judge and never use test outcomes to decide when to retry.

#data((1fr,auto,auto,auto,auto),([Policy],[Calls],[Passes],[USD],[¢ / pass]),(
  ([Original],[411],[227],[0.596],[0.262]),
  ([Original then graph],[467],[245],[0.882],[0.360]),
  ([Graph],[411],[253],[1.469],[0.581]),
  ([Graph then original],[463],[262],[1.629],[0.622]),
),[One result per task. Prices cover model use only. The original produced
56 empty edits; the graph prompt produced 52. Both failed to produce an
edit on the same 25 tasks.],focus:(2,4))

The two retry policies deliver patches on the *same 386 tasks*. Wherever
only one edit exists, both keep it. The entire 17-pass difference comes
from the 328 tasks with two edits: the graph patch alone passes 37 of
them, the original alone 20. A better first choice matters precisely
where the retry rule will never fire.

After the 56 empty original edits, the graph retry recovered 18 repairs.
Filler recovered 14 and another issue’s evidence recovered 11. Against
filler the graph retry won nine cases and lost five. This small subset
gives little confidence that the gain over a plain retry is large.
There is no unchanged-prompt repeat here.

#drawing(69,[Cheapest of the four policies per passing repair as shared
work rises. Assume free tests and graph preparation. The single graph
prompt never leads. Bands end at five cents for display.],
alt:"Use the original up to 0.735 cents, original then graph to 2.404 cents, then graph followed by original.")[
  #let lo = 408 * .73507/5
  #let hi = 408 * 2.40353/5
  #for (x,w,col,txt) in ((0,lo,quiet,"Original"),(lo,hi - lo,sea,"Original then graph"),(hi,408 - hi,rust,"Graph then original")) {
    bar(x,21,w,21,col)
    mark(x,28,w,txt,size:9.5,color:white,weight:"semibold")
  }
  #mark(lo - 26,3,52,"0.74¢",color:sea,weight:"semibold")
  #mark(hi - 26,3,52,"2.40¢",color:rust,weight:"semibold")
  #mark(0,52,48,"0¢",pos:left)
  #mark(50,52,308,"Shared spend per task",color:quiet)
  #mark(360,52,48,"5¢",pos:right)
]

At two cents of shared work, buying the graph only on a retry costs
3.72 cents per pass, beating both one-call options. At three cents the
opposite order wins. Both retries add a serial step on some tasks.
This comparison does not price delay or the risk that a live retry
produces a different response from its archived counterpart.

#pagebreak()
= A smaller packet is worth testing

These two experiments support different conclusions. The first comparison
offers little reason to favour a partially overlapping view over widening.
The graph comparison suggests that specific additional information can
help even when the model already knows where to edit. A practical system
would have to find those locations for itself. Neither experiment shows
that constructing a graph is necessary.

We would first compare three equally sized packets on unseen tasks:
the best lexical matches, direct definitions and call sites, and a
shortened graph packet. Give each the same imperfect localiser and the
same editor. Include the unaugmented prompt and the full graph packet.
Preserve the negative controls. Use the 2,408-token figure as an initial
average budget, not a per-task law.

Repeat unchanged prompts to estimate ordinary variation. Freeze a retry
rule using observable failures before looking at the hidden tests.
Measure the cost and time to one accepted patch, including indexing,
retrieval, verification, retries and abandoned attempts. If direct
references recover the same repairs, there is little reason to pay for
graph construction. If a small packet preserves the gain, the interesting
result is the information it kept.

#sources((
  ("https://github.com/buaabarty/beyond-localization/tree/1d2eba147b25d167110114b775c2c85e04eebf43",
    [B. Yang et al. _Beyond Localization: Context Engineering for Repository-Level Program Repair._ Research artifact, 25 December 2026, revision 1d2eba1. MIT. Our contribution is a paired replay and price analysis of the released records.]),
  ("https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/archives/context_runs.tar.gz",
    [Yang et al. Candidate, pruning and order experiment archive. Generated 8 December 2026. Dataset and issue rights remain with their original authors.]),
  ("https://api-docs.deepseek.com/quick_start/pricing",
    [DeepSeek. API pricing. Off-peak sensitivity rates as of 25 December 2026.]),
  ("https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/rerun/extract.py#L95-L108",
    [Yang et al. Patch extraction and path restrictions, lines 95–108.]),
  ("https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/tables/tab-evidence-transfer.tex",
    [Yang et al. Table 9, evidence transfer, paired here using the DeepSeek system archive.]),
  ("https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash/blob/60d8d70770c6776ff598c94bb586a859a38244f1/tokenizer.json",
    [DeepSeek. DeepSeek-V4-Flash tokenizer, revision 60d8d70. Used as a length proxy for the archived system runs.]),
  ("https://github.com/SWE-bench/SWE-bench/tree/726c5461e2ef52d83cf1ea2107870a8bb3328d57",
    [SWE-bench. Evaluation harness used by the release, revision 726c546. We read the saved test reports rather than re-executing candidate code.]),
))
