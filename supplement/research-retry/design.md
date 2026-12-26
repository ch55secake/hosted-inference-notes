# Prospective comparison on later repair failures

26 December 2026 UTC. This design follows [the historical repetition
count](engineering.md). The 384 problems in [paper 18](../research-gate/protocol.md)
are already fixed. We have not generated any answers on them. The
engineering comparison with 201 old retry responses will choose a
logit margin before this cohort is used. We will record that choice,
the implementation and the analysis in the repository. There is no
outside registration.

## Cohort

Use the original unconditional greedy rewrite on each of the 384
problems, including the shadow responses obtained after routing.
Require the recorded example check to fail. This allows comparison
with archived feedback work even on a task that the live gate solved
locally. One start per distinct problem, no successful first response in
the retry experiment. Use every such failure on the 7B model. For a
smaller transfer on the 4B model use at most 96 failures, taking the
first in a seeded digest order. Do not pool models.

Use only the identity and visible state of those first calls. Preserve
those answers exactly as generated. No earlier retries, supplied fixes
or reserved outcomes enter any prompt, selection or stopping decision.
New feedback is prepared from the visible tests using the same procedure
as in paper 15. Run the decisions and bind them to a digest before the
retry audit. Report the overlap with the separate fixed-budget retries
of paper 18. Overlapping retries are additional measured calls in this
experiment. Never count two trials on one problem as independent.

## Conditions

Use the same four-bit checkpoints, MLX environment and 512-token greedy
limit as before. Use the chat template, a new prompt cache, identical
prefill up to the penultimate prompt token and synchronization on each
request. Run each condition once after a toy warm-up. Order problems and
shuffle trials within each problem by the fixed seeds in the code.

1. **Ordinary feedback** runs the library's greedy decoder on the standard
   retry. Include its pipelined lookahead.
2. **Verification** uses exactly the same prompt. Encode the full previous
   answer including any Markdown, add an end token and verify the entire
   resulting block as in the engineering check. Fall back to ordinary
   decoding after full cache rollback on every miss. A reply that cannot
   be proposed also takes the ordinary path. Charge every attempt,
   including the cost of constructing and checking rejected drafts.
3. **Instruction to change** adds a sentence requiring a change to the
   code and uses the ordinary decoder. This is a separate 7B-only prompt
   control, motivated by Jindae Kim's [experiment](https://doi.org/10.3390/ai7100392).

Compare the complete generated token IDs including any stop, decoded
text, token counts and stop status. The primary question is whether
verification returns an identical greedy answer on every 7B retry
while reducing the total request time, with the lower endpoint of
a paired 95% interval above zero. This is specific to the observed
contexts and kernels. Measure from chat rendering through detokenization.
Exclude setup, warm-ups, feedback construction, local testing and
journaling for the inference comparison. Give costs including the
feedback and local example checks separately. Charge requested replies
even on errors, repeated text, early stops, bad syntax or length stops.
An unchanged answer saves no request or billed output tokens by itself.

## Further use of a verified rejection

On an accepted block only, the same causal scores also determine a
runner-up at each token. Construct up to 192 single-token substitutions
of the raw answer, one per nonterminal position, ordered by increasing
logit loss at that position and then source order. Use the runner-up
from the same score row. Preserve the complete following suffix without
rescoring it. Skip special tokens, malformed replacements and duplicate
programs. Describe the final filters in the implementation record.

Check these proposals only on an accepted block whose verified reply
still fails the visible checks. Keep the first distinct program passing
the four examples in a restricted worker. Require a fresh confirmation
of the same program. If none works, retain the rejected reply. The
extra work is separate from detection. Include the cost of extracting
scores and proposing edits, failed local attempts, confirmation and
worker time. Retain the original verified reply on every missed draft.

Run a parallel comparison on exactly the same accepted failures using
the syntax-tree grammar and 192-trial limit of paper 15. It mutates the
rejected answer. Neither policy displaces a visible pass. Compare these
results with the instruction to change the answer and with stopping
after ordinary feedback. Quantify local false acceptances, not just
the number of new visible passes. Both are secondary analyses. Count
each successful repair once. No result authorizes an automated write.

## Evaluation

Recheck every distinct response on the four displayed examples and
share that visible decision when identical responses occur on different
arms of a task. Freeze the selected proposals for both models. Run the
reserved checks and repeat the reserved audit with twice the timeout
using paper 18's restricted evaluator. Require both a visible pass and
a reserved pass for credit. Use all selected failures in the denominator.

Give gains, losses, false acceptances, totals, conditional hit and miss
times, verification rates and changes in total time. Use 10,000 paired
percentile draws of whole problems with replacement, seed 261220 in
the fixed trial order, with order statistics 250 and 9,750. Report
both success changes and timing. A reduced request time without exact
reply agreement is a trade-off, and a faster retry can still be a
complete waste of a request. No serving or billing conclusion follows
from these local timings.
