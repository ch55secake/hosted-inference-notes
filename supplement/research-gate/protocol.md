# Can a repair agent skip the first request?

26 December 2026 UTC. This comparison follows the results of paper 15.
It uses previously unexamined problems from RunBugRun v2. The protocol
is a dated repository record without independent registration. No model
response or local variant on this cohort has been examined. The enrollment
pass checks eligibility of the supplied buggy submissions.

## Population

Use the first 480 eligible Python training problems under the digest
order and [screen of paper 15](../research-splice/tasks.py), with one
submission per problem. Exclude overlap with either the pilot or main
study by problem ID, record ID, stripped source, or cleaned statement
after folding case and whitespace. Apply the same exclusions within the
new sample. Keep the first 384. Each original must run on four displayed
input/output pairs and fail at least one. At least eight distinct input
sequences remain reserved. Fix membership before any selection. A
[reconstruction](enroll.py) from these IDs avoids rerunning a
time-dependent screen.

## Prospective decision

The reference asks once for a full Python rewrite with the exact
[request of paper 15](../research-splice/generate.py). The proposed
controller tries the original before asking. Use the same tree grammar
up to 192 trials, 25 ms per local check, at most three inner timeouts
and a one-second outer limit. Skip the call only if all of the following
hold.

1. Exactly one distinct passing Python spelling survives in that search.
2. No local trial timed out and the search returned normally.
3. A separate interpreter accepts the same spelling on all four examples.

The added timeout veto guards against treating an interrupted enumeration
as unique. Require the portable spelling to be unchanged up to trailing
whitespace in the confirmation. All other cases request a rewrite, including
all abstentions, ties, parse failures and slow searches. No grading signal
is available. The policy makes at most one first request on any task.
It never replaces a visibly passing model response with a local answer
after seeing that response.

Use greedy four-bit Qwen2.5-Coder-7B-Instruct with a 512-token limit
as the primary model. Run the policy in task order, searching just before
the request decision. Store its full decisions and a digest before sending
any omitted requests. Count every call, including bad formats and length
stops. Repeat the model comparison with Qwen3-4B-Instruct-2507 on the
same examples, using the same recorded search and confirmation for
each problem. The second run tests transfer with fixed local decisions.
The gate sees neither model's result on a skipped task.

## Optional use of the saved budget

After a complete first pass, the controller can spend at most the number
of skipped model requests on feedback retries. For this separate policy,
retry visibly failed generated answers only, in original enrollment
order, stopping at budget exhaustion or when there are none left.
Use the same [feedback request](../research-splice/retry.py) as paper 15.
Never retry a local answer. This is an additional measured pass with its
own charges. It addresses a fixed request count. A retry can have a
longer input or output, and this second policy may cost more tokens or
time than always asking once.

## Counterfactual and scoring

Close and hash the first and budget passes before filling in the skipped
first requests as a separate shadow batch. The reference shares every
first response on non-skipped tasks and uses those shadow responses on
the rest. The experiment pays for all calls, including this comparison.
The first-pass counts are actual requests emitted by the controller.
The always-call reference and time contrasts are reconstructed using
the corresponding measured calls. Log startup separately. No provider
invoice or deployment latency is inferred.

Fix all responses and selected programs for both models before scoring.
Use the [same restricted interpreter](../research-splice/judge.py) and
the held-back standard-input tests. Count a solve only if both the four
visible checks and all reserved checks pass. Count a visible pass followed
by audit failure separately. Do not remove failures. Repeat the reserved
audit with twice the time allowance, holding acceptance fixed. Check the
supplied fixes separately as a calibration, with no change of denominator.

## Estimands

Compare the live first pass with one unconditional rewrite. The primary
statistic is the relative reduction in total calls per joint solve on
the 7B model. Require a positive lower endpoint of the paired interval
and no observed decline in the number solved for a favorable result.
This criterion does not establish population noninferiority. Report
the observed difference and interval for joint solves and false
acceptances, and every gain and loss on the displaced cases.

Report the absolute reduction in calls, total input and output tokens,
input plus four times output per solve, the number of visible executions,
model and local time separately, and a serial charge including worker
overhead and checking. Include timeouts and all attempted calls. Show
the fixed-count policy against the same always-call baseline. Report
the second model separately. All intervals use 10,000 paired resamples
of whole problems with replacement, Python seed 261218, and the 250th
and 9,750th ordered values for a central 95% interval. Count and report
any undefined draws. These are descriptive, marginal intervals. Treat
additional comparisons as exploratory. Never use a passed example as
certification for automatic delivery.
