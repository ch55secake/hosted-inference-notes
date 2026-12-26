# Which coding agent should try first?

Internal study plan, 26 December 2026 UTC. We know the leaderboard, model
names, release dates, task labels, field schema, count of attempts and
cost availability. We have not used any per-task outcomes to select
the cohort or order. This repository record is not external registration.
We make no new model calls. A subsequent protocol will cover tool use.

## Frozen population

Use the three submitted Terminal-Bench 4.1.0 jobs pinned to commit
[567c989](https://github.com/harbor-framework/terminal-bench/tree/567c989ec147751f955f5e29f6c2d57a51f636f2/leaderboard/submissions).

| ID | System | Public Harbor job |
|---|---|---|
| S | Claude Sonnet 5.6, Claude Code 2.1.354 | [5559045d](https://hub.harborframework.com/jobs/5559045d-9e34-59e4-b0cf-ef4825aa86b0) |
| O | Claude Opus 5.6, Claude Code 2.1.354 | [2415032e](https://hub.harborframework.com/jobs/2415032e-4962-550f-8fb8-3ca5264efa13) |
| A | GPT-6.3 Astra, Codex 0.177.1 | [4b30c4e8](https://hub.harborframework.com/jobs/4b30c4e8-e97e-5c34-9e4f-05dfc27246f6) |

Each job lists five trials on each of 66 tasks. A conservative manual
screen by task name before outcome analysis gives [51 retained tasks](tasks.txt).
It omits 15 out-of-scope or uncertain tasks, including sensitive domains.
This is a subset of a terminal benchmark, not a representative sample
of all software work. Use only those 51 task IDs for any record-level
analysis. No extra models enter selection, development, grading or transfer.

Sort each complete label including the prefix `terminal-bench/` by
SHA-256 of the UTF-8 bytes of `frontier-261226/` followed immediately
by that label. Use the [first 11](dev.txt) for implementation and
the [remaining 40](test.txt) as the main comparison. Keep all five
attempts for each system together on each task. Aggregate results
for all 51 tasks are a separate sensitivity. No exclusion of failures,
late or disqualified attempts for a favorable comparison. Audit any
differences between the public recorder and official submission list.
The estimand is the performance of recorded jobs with recorded
binary rewards. Show the effect of any adjudication if it changes these.

## Two attempts and a reliable automated check

After a failure a second system may start from the same clean task
and original instructions. It receives neither the failed answer
nor the earlier feedback. Never pass benchmark grades into prompts.
Access to a pass/fail decision between attempts is an explicit condition.
Without this capability a policy cannot use this stopping rule.

For two different systems average over the full product of five by
five archived attempts on the same task. For a repeat of one system use
all 20 distinct ordered pairs. Charge each first attempt unconditionally.
Stop after the first success. On failure add the second attempt
including its costs even if it also fails. Success is the logical union
of the two original grades. The two orders of a cross-system pair have
identical success for every paired draw under these assumptions.
Never give the controller foreknowledge of either grade. These are
finite archive counterfactuals. No new run receives a second attempt.
A fresh execution need not reproduce either archived result.

The **primary** contrast is S then O against O then S. The endpoint is
the relative reduction in reported model cost per successful task,
computed as a ratio of sums across equally weighted tasks. These two
systems have complete recorded dollar fields in the job metadata. Verify
their interpretation and any differences with token-based charges.
Keep missing entries unknown, never zero. If a primary cost is missing
or the field is unusable, disclose that the endpoint is unavailable.

Require all pairwise success indicators identical and the paired 95%
lower endpoint above zero for a favorable finding. Separately indicate
whether the observed saving reaches 10% and whether the interval clears
10%. Include a single-attempt reference for each system and all orders
including same-system repeats. Identify which methods are dominated on
observed mean spending and pass fraction. An order advantage need not
improve on the best single agent. Report total spending, solved fraction,
attempt count, agent execution time and output tokens separately.
These are attempts, not individual language model requests. Do not
infer an invoice or actual deployment latency. Report missing timing
or cost fields and keep all attempts for the other metrics.

For the A comparisons use agent execution seconds where available,
output tokens, attempts and binary grades. Report the incomplete cost
coverage. Do not impute Astra prices or rank by complete-case costs.
Handle sequential time as a sum. Include a sensitivity replacing agent
time by the whole recorded trial interval. Discuss verifier overhead,
initialization, mixed task difficulty and possible common trial shocks.

## Checks and uncertainty

Verify the order identity for each task by enumeration and by computing
the average cost and pass rate algebraically. Compare each task's
observed benefit with the break-even cost ratio of the two attempts.
With the success union unchanged, S first wins on expected cost on a
task exactly when its mean cost times O's pass fraction is less than
O's mean cost times S's pass fraction. Do not sort on the held-out
pass fractions to choose a deployment policy.

Use 10,000 paired bootstrap draws of entire tasks sampled with replacement
in the order of test.txt with Python random.Random(261230).choices.
Recompute ratios on each draw. Use the 250th and 9,750th ordered values.
Count undefined draws and withhold any affected interval. Present the
per-task signs and the range of leave-one-task-out primary estimates.
Give the corresponding realized estimates under all-five aggregation
for each task, plus a sensitivity pairing the five attempts by trial
ID digest rank in both systems. This arbitrary index pairing assesses
sensitivity to the product rule. It does not recover a natural seed.
No independence claim about attempts or about pair combinations.

Finally test imperfect acceptance. If a wrong first result is mistakenly
accepted it displaces a potential second success. Hold true first passes
fixed. Report the failure acceptance rate sufficient to reverse the
advantage over an alternative under uniform independent errors, where
defined, and bound worst-case losses for a fixed number of erroneous
first acceptances without consulting the unseen second response.
The sensitivity gives consequences under assumptions, not an estimate
of any real test suite's error rate.
