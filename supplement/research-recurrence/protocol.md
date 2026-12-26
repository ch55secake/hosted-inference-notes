# Should the host check whether the retry repeats?

Internal supplement to working paper 20, 26 December 2026 UTC. This secondary
comparison was developed after the historical evidence in
[the engineering pilot](../research-retry/engineering.md) and during collection
of the fresh study. No new retry answers, timing results, verifier outcomes
or grades were inspected for this supplement before fixing the routes.
There is no external registration. The experiment, verifier and original
primary endpoint of [paper 20](../research-retry/design.md) stay unchanged.

## Why this question is separate

The retry verifier can score the entire failed answer and then fall back to
ordinary decoding if it disagrees with the model. A pre-decoding selector
chooses between paying for that check and making the ordinary retry right
away. The selector never supplies a reply, skips a request, changes a
prompt, grades a program or executes an action. A prediction that the old
text will recur cannot authorize returning it. An actual hit requires
paper 20's full verifier, including the end token and the minimum margin
of 0.5. The measurement tests agreement with the separate ordinary call
even after a missed verification and fallback.

## Prior data and all tuning

The training source is paper 15's 180 RunBugRun feedback calls from 100
problems and the corresponding 7B pilot probes. Paper 15 called this file
the test split. It serves as development here. No HumanEvalFix call, later
model response, reserved grade or reference answer enters the fitted rule.
[The preparer](pilot.py) checks both files and links the prompt, previous
answer, input length, request ID and snapshot. The [new study](../research-gate/protocol.md)
excluded prior problem IDs, submissions, source and normalized statements.
The route builder rechecks disjoint problem and submission IDs.

Development examined repeat and margin-qualified rates grouped by first
reply length, first prompt length, their ratio, prompt growth after adding
feedback, syntax validity, stop status and whether parsing changed the raw
reply. We also inspected pilot verification times and historical ordinary
decode durations as rough diagnostics. These come from different runs and
cannot support a paired timing claim. No timing was fitted or imported
into the new measurements.

We chose a cutoff of 64 first-response output tokens. Among 42 shorter
first answers, the verifier accepted 21. Among the other 138 it accepted
89. One of the latter first calls reached the length cap. The final gate
therefore sends 137 to verification and 43 to ordinary decoding, retaining
13,496 of 14,413 ordinary retry tokens on accepted pilot probes. It predicts
exact repetition correctly on only 126 of 180, compared with 137 for
always predicting a copy. This development choice asks whether selectivity
saves time even with a weak classifier.

The secondary score estimates verification acceptance using four first
length bands, below 64, 64 through 127, 128 through 255, and 256 and up,
crossed with a bit for a difference between raw and parsed reply digests.
Parsing can remove fences or other formatting. On normally stopped first
answers, each cell with h accepted blocks in m cases receives probability
(h+1)/(m+2). Assign zero to length stops. The historical leave-one-problem-out
mean squared error is 0.2432 against 0.2404 for a smoothed constant. These
pilot checks are descriptive because the same development data motivated
the features and cutoff. [development.json](development.json) supplies the
frozen sufficient counts. No tuning depends on the new feature distribution.

## Pre-decoding choices

Start from the committed public first replies in paper 18, using the
original rewrite or its shadow on each problem. Take failed visible
checks only. Ignore all prior budget answers and local-search decisions.
Use paper 20's digest order. The primary sample is all 218 7B failures.
The transfer uses the 24 measured 4B starts specified by
[the resource cap](../research-draft/resources.md), preserving their
predeclared order. No pooled or extrapolated 4B estimate. No later retry
fields, prompt lengths, generated lengths, block scores, eligibility flags
or times reach the selector.

The [selector](selector.py) sees just the first output token count n, whether
the first reply stopped normally and whether its parsed digest changed.
The cutoff policy uses only the first two. IDs establish linkage, study
order and deterministic tie-breaking. The [route builder](freeze.py)
produces numeric [7B](routes-7.jsonl) and [4B](routes-4.jsonl) assignments.

* Ordinary always uses the ordinary retry. Verify always invokes the full
  verification condition including its measured fallback, even when no
  proposal is possible.
* The primary selector for this supplement invokes verification if the
  first answer stopped normally and n is at least 64. It uses ordinary
  decoding otherwise. It selects 188 of 218 and 8 of 24 respectively.
* The secondary batch analysis permits K = min(floor(N/2), number of
  normally stopped starts) invocations, only on normally stopped starts.
  All first answers in the batch must already exist. Rank by decreasing
  n times the fixed historical probability, or simply by decreasing n.
  Break ties by study order. Both rules spend K attempts, 109 on 7B and
  8 on 4B. Their choices differ on eight 7B and zero 4B starts. This quota
  limits attempts only. Count the actual draft tokens, attempted and
  eligible checks, earlier lengths, verifier times and total request time.
  Compare with the exact expectation of a uniformly sampled subset of
  the same K stopped starts without replacement. Never treat an unobserved
  attempt as free.

## Endpoints and checks

For each problem use the measured ordinary duration O and verification
duration V, from chat rendering through detokenization in nanoseconds.
They use identical prompts, fresh caches and the same model. Check
fingerprints, lengths, thresholds, trial order, timing decomposition,
fallback and hit metadata against paper 20's ungraded commitment.
Charge the complete measured V, including proposal construction, scoring,
rollback and any ordinary fallback. Do not add its internal verify timer
again. Exclude alternative-prompt trials, local edits, worker time, setup
and prior calls from request time. Also give the serial comparison with
measured feedback and example checks, and a sensitivity using the same
ordinary prefill on both arms so only the measured decoding phase differs.
Flag additional launches. The journals price completed requests only.

For selector g, the primary estimate on 7B is

    1 − sum((1−g) O + g V) / min(sum(O), sum(V)).

The signed time saved is the smaller of the gain on checked cases
sum_g=1(O−V) and the loss avoided on skipped cases sum_g=0(V−O).
Report both groups, raw ordinary repeats by reply digest, accepted
blocks, accepted repeats agreeing with ordinary output, ordinary output
lengths and all paired costs. A successful repeat check is agreement
with a retry. It need not solve the problem. Show always-repeat and
always-change predictors alongside cutoff accuracy. Distinguish raw
text repetition from verification success under the margin.

Every selected reply must agree with ordinary in token-ID digest, text
digest, stop status and output length. Record all mismatches, including
those on rejected blocks, and report agreements for the full verification
control as well. The numerical comparison keeps both constants regardless
of disagreement. Report the faster constant's agreement separately.

Draw 10,000 paired whole-problem bootstrap samples of size N with replacement
in sealed order, using Python Random(261220).choices. Reselect the cheaper
constant on every draw. Use sorted elements 250 and 9,750, one-based.
Intervals resample the paired measurements conditional on the fixed
pilot. They omit run-to-run timing variation. The primary selector only
qualifies as faster in this replay if all selected replies agree and
the lower endpoint exceeds zero. Also report the signed break-even extra
cost per dispatch, the exact total saving divided by N, and the result
after charging one additional millisecond per retry. Gate overhead was
not timed. This charge is a sensitivity and makes no claim about the
actual implementation cost.

The quota comparison is descriptive for this fixed batch. Report uniform
expected costs and expected disagreements. Separately show the timing of
a policy told whether the ordinary text repeats, and a policy told
whether the verifier accepts. Neither is available before decoding.
An optimistic lower bound on total time sums the cheaper observed arm
on each case giving exact agreement, with ordinary mandatory on every
mismatch. Under the quota, take at most K positive exact gains on eligible
stopped starts. These are finite replay bounds over two measured choices
and exploit realized timing noise. No new calls or tests are run.
No result establishes production speed, output guarantees or billed
token savings.
