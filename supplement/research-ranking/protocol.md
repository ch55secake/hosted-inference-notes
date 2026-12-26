# How many edit locations fit in one generated token?

Internal plan of 26 December 2026 UTC. Fixed before inference for this
experiment and the four-arm label study. We know that one lexical
selection hits a visible changed line in 22 of the earlier 144 issues.
We have verified the patch parser, the counts of eligible issues and
that the two samples do not overlap. No neural ranking result is known.
There is no external registration.

## Fixed sample and task

Use the 144 cases from [the label study](../research-handles/protocol.md)
and repeat its [exact sampling rules](../research-handles/select_cases.py)
on the other 514 prefix-matched requests. These supply another 57
repositories. Treat the **201 distinct repositories together** as the
primary sample, also giving the two parts separately. All visible
answers and the exposed code come from the same base revision. The
problem text and a view of a single known correct Python file are
provided. Select up to five different nonblank old rows. An issue is a
hit if any selected address was in a visible deletion or replacement in
the reference patch. Ignore hidden targets. Credit all five slots even
if one would cost more to inspect than another. Do not run any patch.
No claim about complete fault identification or passing tests.

## Four conditions

Start with all complete nonblank addressable rows in the earlier clipped
view. Discard the two partial fragments. Keep source order, indentation
and each row's original single-token dictionary label, leaving gaps in
the alphabet. Mark omitted spans with an unselectable ellipsis. Use
the exact same issue, path and source snapshot in every condition.

1. **Full list.** Ask for five labels, highest priority first. Decode
   greedily up to 32 tokens. The primary parser accepts the first five
   distinct, valid standalone labels anywhere in the response, even
   if a label occurs in explanatory prose. A strict check accepts only
   five valid and distinct whitespace-separated labels.
2. **Full scores.** Ask for one label. Keep the five distinct labels
   with the greatest first-token scores among visible valid candidates,
   resolving ties by smaller token ID. Stop after one output token.
   Even a malformed first token supplies a vector. This forced ranking
   spends all five slots and has no abstention mechanism.
3. **Short list** and **short scores.** Repeat on a lexical subset of the
   same visible rows. Use [the prior BM25 tokenization](../research-handles/baselines.py)
   on nonblank rows within the same view. Take up to 24 highest-scoring
   rows, ties in source order, and add each immediate neighbor at ±1
   if nonblank and visible. The resulting set has at most 72 rows.
   Keep the original labels. Neither retrieval nor inference reads the
   reference patch. A dropped target still counts against the method.

Qwen2.5-Coder-7B-Instruct is primary. Qwen3-4B-Instruct-2507 is a separate
transfer check on the same cases. Use the four-bit MLX snapshots, two
synthetic warm-ups per model, fresh contexts, randomized file order,
and randomized arm order within file. The first token is charged even on
a stop. Count every call, malformed response and empty selection. Keep
both answers and hashes locally. Publish numeric decisions, including a
literal digest for every response, without the underlying code.

## Controls and estimands

Compare **short scores to full list** for demand under a five-row
inspection budget. Report hits, gains, losses, total input, output, and
`(input + 4 × output) / hits`. Count the full prompt as fresh input and
ignore prefix reuse. The units are illustrative, not an invoice. Report
the two intermediate cells to separate the effects of the input and
the decoder. The test for improving model resources per hit requires a
positive lower bound for their relative reduction and no fall in the
observed hit count. A lower cost per hit with fewer hits is a trade-off.
Give the paired hit change with uncertainty even if this rule succeeds.
A difference compatible with zero does not establish equivalence.

Compare with the top five lexical rows alone, requiring no generation.
Call neural reranking an improvement on this baseline only if the
paired 95% interval for the hit difference lies above zero. Other
controls are descriptive. Compare short scores and short list, full
scores and full list, and a five-slot policy filling unused generated
slots with BM25. Also use first-token scores from the list question
as a diagnostic while charging the entire list. Simulate a service
returning only its best 20 tokens, with and without lexical fallback.
Report hit at one as well as at five, the number of lexical shortlists
with a target, strict list validity, the frequency with which the top
vocabulary token is a label, and how many vocabularies return five valid
labels within the first twenty. An API can expose a different ordering
or no scores. This is an access requirement, not a server measurement.

Elapsed time runs from view construction and lexical retrieval where
applicable through chat formatting, local generation and selection,
excluding out-of-band diagnostic calculations, loading, warm-ups and
upstream file access. Compare timings separately from token counts.
Use paired percentile intervals resampling the 201 repositories
together with their alternate outcomes, 10,000 draws, Python seed
261228. Report any undefined ratio draws. Report both model results
individually. Do not pool models as independent observations. Treat any
other comparison as exploratory.
