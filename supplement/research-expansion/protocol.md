# Should a second coding session change its configuration?

Working paper 39, internal protocol, 26 December 2026. This plan is fixed
after an audit of source structure and eligibility, before computing any
association between a selected setup and the grades, call totals or costs.
These are public, previously studied outcomes. The publisher's general
claims, method, choice of settings, selection of unusually variable tasks
and prior cheap-first retry study are known. The latter combines different
source files. We compare switching versus repeating the same two settings
within a file, holding the distribution of the first setting fixed.

## Pinned panel

Use [HalfToken](https://huggingface.co/datasets/mertdurukan/halftoken-runs/tree/bb24d8824d322d53b4e2de9e6297bc777a02b251)
main runs only, SHA-256 of runs.jsonl
`ac62544f27b6654be47d014b1c2b6de036ae0aad349391ac2160b3f37ec1508c`,
dated 24–26 December 2026, Claude Code 2.1.358. Verify original
[metadata](https://github.com/mertdurukan/halftoken/tree/9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e/bench)
and the exact single-entry model usage key in every selected row with
[sources.py](sources.py). Never use another model, earlier CLI version,
mixed-model run, external context, downloaded program or archived action.
Model usage labels cannot establish every serving or routing decision.
Check all selected numeric fields against the original rows. If expected
fields, membership or pins disagree, stop and record the discrepancy.

The source covers 94 SWE-bench repairs after the author omitted six tasks
whose reference fixes failed in the environment. We screened all 94
public upstream pull request titles. Restrict to [eligible.txt](eligible.txt)
in file order, SHA-256
`7c5320cee95247416eb30ba3d4d484ba658f468384a130dfcd94325c9aeec3bf`.
These 75 tasks comprise 26 Django and 49 SymPy pull requests. The underlying
pull requests date from 2016 to 2020, despite the recent runs. Exclude
sensitive or uncertain topics including identity, security, number theory
and engineering applications. We make no safety or difficulty judgment
about excluded tasks. Neither prompt text nor patches enter the analysis.
The eligible key/metadata projection from sources.py has 759 rows with
SHA-256 `7cb43e1db8b134234125a5677469fed776535ae1b3d3e05be3e5eb0745973993`.
One Opus row has no partner, leaving 758 observations for the following
comparisons. No replacements.

Within each source use stock (A) and slimskills (B) only. These identifiers
mean the shipped setup and a bundle disabling certain tools and bundled
skills and choosing the Concise output style. Both use the source runner's
high effort, web-disabled harness and 80-turn limit. Require exact
`claude-sonnet-5-6` for the first three sources and `claude-opus-5-6`
for the fourth.

| Source | Complete settings | Use |
|---|---|---|
| swe-streams.ndjson | 75 tasks × 2 rounds × 2 | Primary and cost comparison |
| swe-concise.ndjson | 8 tasks × 10 rounds × 2 | Descriptive stress panel previously selected for variable outcomes |
| swe-builder.ndjson | 75 tasks × 1 round × 2 | Separate Sonnet order check, only the two specified arms |
| swe-opus.ndjson | 74 tasks × 1 round × 2 | Separate Opus order check |

The absent B row for sympy__sympy-13091 in swe-opus excludes that task
from Opus comparisons alone. The main Opus order estimate uses the 68
pairs also matching repository order and shard, with all 74 pairs as a
sensitivity. The single-round files do not support a same-setup retry.
Do not join outcomes across files, pool effects across panels, or claim
independent replication on overlapping tasks.

## Actions and primary contrast

Assume a reliable acceptance check after each submitted attempt. Pay for
one session. Accept it on a pass. On failure buy one clean attempt from
the original task and return its result. No solution, feedback or state
moves to the fresh attempt. No policy can know either grade before paying
for that attempt. We charge no extra grading overhead. Hidden benchmark
grades provide the reference check and are generally unavailable during
live work. A replay identifies an average over the recorded slots. It
does not establish the outcome of an actual rerun.

In each repeated panel let m be its number of rounds. Select a task
uniformly and ordered distinct rounds r,s uniformly from its m(m−1)
possibilities. The first session uses round r, the second round s. Compare
a fair coin choosing AB or BA with a fair coin choosing AA or BB. Reuse
the same first choice in the comparison. The one primary endpoint is
the success probability of switching minus repeating, on the Sonnet
swe-streams panel. For task t let d_r equal A's binary success minus B's
in that round. Verify the task contribution by direct enumeration and

    D_t = sum_{r != s} d_r d_s / (2 m (m-1)).

A round disagreement can favor switching or repeating according to
whether the same setting wins in the other round. For m = 2, the task
contribution is +1/2 when the same setting uniquely wins twice, −1/2
under a reversal, and zero otherwise. Report all nine d_1 by d_2 cells.

Use one directional decision for the primary comparison. Conditional on
the discordance indicators and first-round orientations, assume independent
fair orientations of second-round disagreements under the null of no
persistent advantage for a setting. Among tasks with both rounds
discordant, count agreements. Report the exact upper binomial tail at
one half, or 1 if none is informative. Declare support for a positive
switching gain only if p ≤ 0.05 and the whole-task paired bootstrap
lower endpoint is strictly positive. A nonpositive result is not evidence
of equivalence. Slot drift, dependence across neighboring tasks, cache
history and shared schedules can invalidate the null. No population-level
causal claim follows.

## Interaction and charge accounting

For A, B, AA, BB, AB, BA, the equal switch and equal repeat mixtures,
report the pass probability, mean starts, mean recorded assistant tool
requests, calls per returned success, mean CLI turns and turns per success
where supported. Use ratios of pooled expectations. The main interaction
measure is the sum of the tool_use counts in calls. It counts requests,
including possibly unfulfilled requests. It is distinct from the number
of model calls and from tools, the count of available tools. Report
input, cache-read, cache-write, output and total tokens separately, verify
the total and avoid comparing concurrent wall times. Decompose added
calls after failure and calls saved by stopping on success. Check that
AB and BA have identical average pass rates under the balanced design.

Compare AB, BA and their equal mixture with the best task-independent
randomized combination of A, B, AA and BB at no more than the corresponding
mean tool-call budget. Enumerate feasible single policies and two-policy
mixtures meeting the budget. This is a retrospective envelope. It can
choose the best control on the evaluation data. Report success gaps,
recomputing the envelope within each task bootstrap. If the budget is
infeasible, report that fact. All efficiency and frontier comparisons
are secondary.

Only swe-streams round 1 has uniformly unsharded sessions. There compare
A, B, AB and BA using the same matched round within each task. Report
estimated list charge per request and per returned success, paired
BA minus AB differences, and tool and turn costs. Use the recorded
total_cost_usd plus overhead exactly once and check zero overhead for
these settings. This represents subscription usage at list prices.
No invoice, individual request charge or live cache benefit is identified.
Do not use sharded sessions for a price claim. SWE rows lack the
per-prompt costs list.

## Schedule and sensitivity

The stored order field indexes the task within a repository stream.
It is not an indicator of which treatment ran first. The concurrent
runner appends completed records. Check row-order asymmetry, repository
order and shard matching. Report these as possible confounding.
Use both chronological directions 1→2 and 2→1 separately in streams.
Repeat the primary estimand on the 59 tasks whose A and B shard labels
match in round 2, including both missing, and the 24 tasks with both
rounds entirely unsharded. Also report the estimate by repository. For
cross-setup policies only, compare the same-round and all-pairs success
rates with the primary distinct-round design. These alternatives change
coupling and cannot supply same-slot repeats. In the enriched panel
check the distinct-round contrast across all rounds and the disjoint
first-five to last-five cross-block comparison.

For each panel resample entire pull requests, paired across settings
and preserving the task count per repository. Use 10,000 draws, Python
random.Random(392026).choices, fresh seed per panel, tasks in file order
within Django then SymPy. Report sorted ranks 250 and 9,750, paired,
for the primary difference, the call-budget gaps and the BA minus AB
order differences in tool calls and calls per success. Include charge
differences where planned. Record undefined cases, withholding any
affected interval. Also report the primary leave-one-task-out range.
No attempt or ordered pair is an independent sample for inference.

Recalculate the primary identity, order accounting and cost frontier
independently and test small synthetic panels with exhaustive enumeration.
Publish scripts, membership and aggregate numeric results only.
