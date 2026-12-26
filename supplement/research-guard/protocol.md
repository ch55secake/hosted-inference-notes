# Study 24. When may ambiguous local repairs displace a model request?

26 December 2026 UTC. Prospective analysis of an existing cohort,
with additional visible measurements. This is a dated repository record,
without independent registration. We use neither new model queries nor retries.

## What was known

Study 15 supplied the development set of 412 RunBugRun starts, their
grades, the one-second search sensitivity and a first rewrite per start.
We explored selection rules on those data. We know study 18's public
protocol, fixed membership of 384 new problems, worker code, schema,
and that the unique rule skipped 50 requests. At specification time the
study 24 analyst has not inspected individual study 18 decisions, model
answers, grades or other outcomes. Study 18's requests are being collected
for its own protocol. Its independent investigators have access to the
generating process. Do not represent this as a new live deployment,
a new independent sample relative to study 18, or prospective enrollment
of every observation.

On development, 68 clean source searches had more than one survivor.
The first solved 45. The 14 with exactly two survivors all solved.
With any multiplicity above one, requiring the same first SHA-256 and
the same count under every single-example deletion selected 17, all
passing. Four overlapped the two-survivor group. Their union selected
27 with nine gains over the rewrite and no losses. A separate behavioral
agreement test below selected 25 with 23 correct. These are discovery
results using study 15's visible survivor and reserved grade, before
requiring an extra confirmation. No development outcome is validation.

## Locked cohort and decision

Retain all 384 starts in study 18's frozen membership, one per problem.
Reuse its original search and unique confirmation. A clean search has
zero reported inner timeouts, no abort and no outer timeout. A survivor
is a distinct portable Python spelling accepted by the original bounded
search. Reuse exactly the original first spelling. Never choose a later
survivor, a result from a deletion, or a generated program on a locally
accepted task. The selector cannot see any model response, reference
program, reserved data or grade.

* Keep the unique rule. For one clean survivor, skip only after study
  18's separate check passes all four examples and returns the same
  spelling up to trailing whitespace. Otherwise ask.
* For exactly two clean survivors, require that same kind of independent
  full confirmation of the first. No deletion is needed.
* For more than two clean survivors, run **all four** source searches
  in displayed order after deleting one example at a time. Use a new
  isolated worker per search with the same original program, grammar,
  192-trial cap, 25 ms local checks and one-second outer limit. Retain
  the worker's rule to abstain if the original passes the reduced set.
  Every run must be clean and return the original first spelling digest
  and original full-set survivor count. On agreement require independent
  full confirmation of the original first candidate.
* Any other case uses one model request. A failed confirmation also
  falls back to that request. Use the recorded first rewrite of study 18
  for this problem and model, including its measured check. Always asking
  uses study 18's corresponding shadow reply on every unique skip. No
  policy requests a second model answer.

The primary policy is called **guard**. The primary comparator is
**unique** from study 18, before spending saved requests. Further
comparators retain the unique branch unless explicitly stated.

1. **always** makes one unconditional request and does no source search.
2. **two** adds clean pairs only.
3. **stable** requires the deletion rule at *every* clean multiplicity above one.
4. **all** admits every clean ambiguity.
5. **probe** uses the independent study 11 search on every clean ambiguity.
   Require normal completion in one second, no reported timeout, the same
   survivor count as the original, at least one unlabelled probe and one
   behavioral class. It has a 15 ms trial budget and up to 32 perturbations
   of displayed integer tokens. Its empty reserved field is never evidence.
   Agreement of counts does not prove the workers observed identical lists.
6. **nonempty** and **first** keep the pair exception and run all four
   deletions above two. All must be clean. Nonempty requires at least one
   survivor each time, first the same first digest each time. These separate
   the effect of the unchanged program passing a subset from the information
   in the ordering and counts.

Every local policy requires the same full confirmation before omitting a
request. All controls and ablations, including guard versus two, are secondary.

## Data separation, execution and prices

After this specification and study 18's ungraded decisions are preserved,
use only the visible tasks and saved pre-model search and confirmation
records. For each clean ambiguous task, measure the probe, all four
deletions, and a single independent full confirmation, even if only the
all policy needs it. The individual policies pay only for the measurements
they would need. Use unchanged isolated macOS Python 3.13 workers, serially.
Keep the public decision ledger free of program text. Bind its choices,
input identifiers, digests, counters and times before opening any reserved
grade, including study 18's. Confirmations are independent executions on
old examples. They provide no new labels.

Score each newly accepted spelling only after the decision commitment.
Use study 18's existing grades whenever the confirmed digest on that
problem was already evaluated there. Otherwise use the same isolated
reserved judge at one second and independently at two seconds. Keep
the visible decision fixed. Retain every failure, timeout and unparsed
answer. Require a visible pass and all reserved tests for a solve. A
visible pass that fails the reserved audit is a false acceptance. A
visibly rejected answer is unresolved. Report the disposition of every
displaced model answer and all switches in correctness.

Count all measured first requests a policy would use, input and generated
tokens, input plus four times output, generation time, model check time,
local search and confirmation time, and their serial sum. Include worker
startup and failed or interrupted searches. Report search counts, trial
counts where observed, timeout indicators, and all confirmation attempts.
Counters lost at timeout cannot be charged as zero elapsed time. Report
the cost of collecting the union of measurements separately. Do not
charge offline grading, study 18's optional retries, warm-up or model load
to these first-pass policies. Also price stopping at the first failed
deletion for guard, using recorded prefixes with identical choices.
This last calculation assumes unchanged timing of included workers.

## Predictions, comparisons and uncertainty

For Qwen2.5-Coder-7B-Instruct the primary estimand is
`100 * (1 - (calls_guard / solves_guard) / (calls_unique / solves_unique))`.
Predict a positive lower endpoint for its paired 95% interval and no decline
in observed solves. Require both for a favorable primary comparison. This
criterion can coexist with more false acceptances. It cannot certify
noninferiority, safety, or faster execution. Also predict that some of
the new skips will be at multiplicity above two and that guard will have a
lower observed error fraction among added local acceptances than all.
Do not redefine the primary rule after seeing outcomes.

Report paired changes in solve and false acceptance rates, gains and
losses, calls and resource rates per solve. Repeat with Qwen3-4B-Instruct-2507
on the same problems and local decisions. Do not pool models. Compare guard
with always and two, and each extension with unique. Repeat point counts
at the longer audit limit. Show added local outcomes separately for exactly
two and for the larger stable sets. Report two-sided exact 95% binomial
intervals for the false acceptance fraction among additional accepted
local proposals, and for the fraction displacing a correct model answer
with an error. Show the one-sided 95% upper bound if a count is zero.
These conditional intervals assume independent exchangeable problems.
An empty denominator yields no estimate. They are descriptive following
policy development, and do not establish a deployment risk bound.

For paired contrasts use 10,000 bootstrap resamples of 384 whole problems,
Python random.Random(261224).choices with replacement, same draws across
policies and models. Use ordered draws 250 and 9,750 for each two-sided
95% percentile interval. Count undefined ratios and withhold such an
interval if any draw is undefined. No multiplicity adjustment. Treat
other diagnostics as exploratory. Report both models even if they disagree.
