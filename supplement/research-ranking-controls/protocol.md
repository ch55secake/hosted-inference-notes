# How strong is a five-row lexical control?

26 December 2026 UTC. An internal exploratory extension of
[paper 17](../research-ranking/protocol.md). This plan and all numeric
top-five predictions are fixed after inspecting the unlabeled task
packets and before comparing these predictions with the answer key.

## What was already known

Paper 16 used 144 of the same issues. Its published aggregate row
selection results were known, including 22 first-choice hits for
ordinary BM25 and 14 for indexing a row with two neighbors. Aggregate
information from the preceding studies was available in the project.
This control is a subsequent analysis on reused cases. The person
implementing it did not consult paper 17's journals, model selections
or new per-case targets when constructing it.

The 57 other cases come from the 514 requests tagged development
in the original snapshot split. That split would leak target data
into this experiment if used to tune retrieval. We used no labels
for tuning. We inspected only the unlabelled packets, the task design,
the original lexical code and summary counts. There are 74,796
nonblank candidate rows. In an input audit, 137 issues mentioned
a visible underscore or mixed-case string and 41 contained a stripped
candidate of at least 12 characters verbatim. The constants below
are heuristic. No model, generation or inference is used for the
new rankings.

## Frozen choices

Keep exactly the 201 cases, rows, issue texts and original BM25 order
from [views.py](../research-ranking/views.py). Return five distinct
nonblank rows. Each row is represented by nonnegative contributions.

1. Compute the original within-file BM25 per query term, preserving
   paper 16's splitting on underscore and camel case. Compute another
   BM25 over lowercased intact ASCII identifiers, digit sequences and
   ordered pairs of adjacent retained tokens within a line. Ignore
   tokens of length one. In that channel give weight two to unigrams
   with an underscore, lowercase-to-uppercase transition, preceding
   dot or backtick, or following opening parenthesis in the issue.
   Give other features weight one. Retain each query feature once at
   maximum weight. Both channels use k1 = 1.2 and b = 0.75.
2. Divide each channel by its largest row total, leaving an empty
   channel at zero, and keep the feature spaces separate. Add a
   feature of weight 0.5 for a stripped row of 12 characters or more
   found verbatim in the issue. Its key is the stripped text.
3. To these direct features add a quarter of each immediate neighbor's
   direct features. Use original addresses at offsets −1 and +1 only.
   Blanks, hidden rows and clipping seams cannot contribute.
4. For row i let c(i,t) be its resulting contribution for feature t.
   Select greedily by the increment of
   `sum(i in S,t) c(i,t) + sum(t) max(i in S) c(i,t)`,
   with a zero maximum for the empty set. The first term rewards
   strong individual matches. The second encourages covering query
   terms still weakly represented. Prefer the earlier row on ties.

Designate this last full-view rule as **coverage**. Also give the
original BM25, direct features alone, context without the maximum term,
and the same coverage rule restricted to the original BM25 shortlist.
The restricted rule computes features on the full view, then limits the
five returned addresses to that shortlist. It receives no labels or
neural scores. No control may be selected after observing hits.

## Measurement

Use exact hit at five and report hit at one. A hit includes any visible
old row deleted or replaced in the reference patch. Report the 144
and 57 cases separately as well as the pooled 201. The designated
contrast is coverage minus original BM25 on hit at five. Report paired
wins and losses and the 2.5th and 97.5th percentiles over 10,000
resamples of all 201 issues in views.sequence order using Python
random.Random(261228), randrange, one-based sorted positions 250 and
9,750. The issues have distinct repository names. The interval concerns
the case mix conditional on the chosen method. No new confirmation
claim follows from it.

When released model decisions are available, compare short scores minus
coverage with the same paired calculation, separately per reader. Full
scores and the restricted lexical variant are descriptive checks. A
difference spanning zero is inconclusive. Do not pool model results,
postselect a rule on the targets, change the original paper's decision
criterion or claim equivalent performance. No elapsed time comparison
or model-token charge is assigned to this text-only control.

## Numeric commitment

The [rule](rank.py) with CPython 3.15.3 produced
[predictions.jsonl](predictions.jsonl), SHA-256
`160c084964d7bf0904176233e937a1d30e1d509834033064ee801131eb33ef28`.
It contains 201 rows and no code or issue text. Each row consists of
the sequence index, sample number (0 for the 144), candidate count,
shortlist count, and five lists of original line numbers in the order
BM25, direct, context, coverage, restricted coverage. The two packet
digests are hardcoded in the reader. The original BM25 and coverage
lists overlap in 592 out of 1,005 selections, ignoring order within
each issue.
