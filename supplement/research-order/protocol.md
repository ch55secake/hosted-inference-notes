# Where does a local search belong in a two-request repair loop?

26 December 2026 UTC. This analysis is planned after the comparisons in
[paper 15](../research-splice/README.md) and before any searches or
generations on the 384 problems in [paper 18](../research-gate/protocol.md).
The study uses the same first calls and local decisions as paper 18 and the
same new feedback calls as [paper 20](../research-retry/design.md).
It requires no new model output, execution or additional audit.
It is a paired replay on one sample shared by the three studies.
There is no independent registration.

## Decision and timing

Consider an agent with at most one initial rewrite and one ordinary
retry after a failing visible check. The starting program, four visible
examples, 192-trial syntax-tree search of the original, timeout veto
and confirmation are fixed by the earlier protocols. No program proposed
on the basis of a reserved check is eligible. Use the response in
paper 20's ordinary control for every retry. In particular, never pick
the better of that answer and a budget retry from paper 18.

* **Base** requests a rewrite and uses the retry on every visible failure.
* **Late** requests the same rewrite. Only on a visible failure does
  it search the starting program. Use the confirmed local answer when
  available, retry otherwise.
* **Early** searches the same program before the first request. Where a
  confirmed local answer exists, return it. Otherwise follow Base.
* **Stop** takes a single rewrite. **Late stop** tries the same local
  rule after failure and makes no second request. **Early stop** omits
  the retry from Early. These show what the second call buys on each
  route.

The local decision must be identical for Early and Late. Replay it in
both positions, even for a shadow answer. Charge the measured search
and confirmation only to routes that would perform them. Timing assumes
that reordering does not change any measured duration, output, timeout
or pass. Charge all reached requests including format failures and all
necessary visible checks. Include feedback construction, search and
worker overhead. Sum as a serial execution, separately report input,
output, input plus four times output, request count and local time.
Exclude warm-ups, setup, journals, hidden grading, network and queueing.
This is a cost reconstruction from measured actions.
It cannot establish end-to-end latency.

## Hypothesis

On Qwen2.5-Coder-7B, use all 384 unconditional first replies including
the shadow replies and the complete ordinary follow-up set. The primary
question is whether Late reduces total requests per joint solve relative
to Base. Use the same decision rule as paper 18. Require a positive
lower endpoint for the reduction and no fall in the observed solve count.
The pair uses exactly the same two prompts and replies when local search
abstains. Require a visible and a reserved pass for a solve. Report
all lost and gained solves and false acceptances, including a recheck
at the longer reserved timeout. When one policy gains both solves and false acceptances, report the
penalty per extra false acceptance that cancels the gain in solves.
Report call and serial-time reductions separately. Never infer a
population guarantee, safe automatic delivery or noninferiority.

Compare Early against Late with the same accounting. Verify algebraically
and by counting that only tasks with both a confirmed local answer and
a visibly passing rewrite can change the selected answer between these
routes. Check that the change in false acceptances is exactly opposite
the change in solves on this set. Report the incremental call cost of
obtaining an extra solve through a retry after trying the local rule.
Where a ratio is undefined, show its counts.

Use 10,000 paired resamples of whole problems with replacement in
enrollment order. Use Python seed 261221 and order statistics 250 and
9,750. Withhold a ratio interval if any draw lacks a denominator. Report
marginal intervals for call and time savings per solve and changes in
solves and false acceptances. The primary comparison alone determines
the main decision. All other contrasts are descriptive.

## Transfer with missing retries

Qwen3-4B has at most 96 measured ordinary feedback responses. Keep all
384 problems. Do not treat an unmeasured retry as a failure. Early
against Late remains identifiable in calls, difference in solves and
difference in false acceptances, even if every retry is missing.
Count the missing feedback calls separately according to whether
a local answer would displace them. Give finite-sample lower and upper
bounds on Late against Base in solves and relative requests per solve
by allowing the unobserved retries to succeed or fail. Require a common
outcome for an unmeasured retry used by both routes. In the absence of
a recorded duration do not price a missing retry. Do not pool models.

## Secondary uses of a retry

For the 7B study, repeat the accounting with paper 20's verified,
change-instruction, token-substitution and tree-search responses on
each reached retry. Always report disagreement of verified and ordinary
responses separately. No variant can repair a first response accepted
on the visible examples. Do not select a strategy by its held-out
performance or use the combinations to change the primary criterion.
The conditions were motivated by the earlier study's frequent exact
copies. They share calls, grades and tasks with paper 20.
