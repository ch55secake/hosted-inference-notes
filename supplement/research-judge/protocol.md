# Shell receipts and a single fresh retry

26 December 2026. Fix the decision rules and analysis before linking any process
status to a trial grade or inspecting their joint distribution. This is a new
analysis of reused panels. It is not an untouched benchmark or a prospective
model experiment.

## Records and prior information

* The primary cohort is the 50 case IDs in [cases.txt](cases.txt) selected in
  working paper 30, three distinct GPT-6.3 Astra attempts per task in
  [Zero2Repo](https://huggingface.co/datasets/Amorth710/Zero2repo_Trajectory/tree/df4217feaee3921e169986d3b462efe3d50c58d7).
  Native sessions are pinned by length and SHA-256 in [sessions.json](sessions.json).
  Require the requested and resolved model to be gpt-6.3-astra with an optional
  openai/ prefix. Check the native CLI and each available turn model. Use final
  binary reward and solve_seconds from runs.jsonl, SHA-256
  79524fbd6eefe05d7b875d7124d03ed7faa6ad6939ef1d1a1de78a5aec5abf53.
  The prior timing projection has SHA-256
  f850ece58804dc7838df09d1caf132942426d9a7d56bbed38cb39ea8089b07ff.
  Retain only these cases and this model. Earlier aggregate results include
  timely submission on all 150 trials and 86/300 attainable ordered pair
  successes. A metadata pilot examined the first five case directories,
  including two outside this panel, before learning the prior panel restriction.
  No outcomes from them informed the rule. The in-panel structural census found
  4,652 command and poll receipts, including two exit header formats, running
  notices and unmatched formats. No signal counts by exit value or case grade
  have been calculated for this study.
* Transfer independently to the 40 designated test tasks in the working paper
  30 Terminal-Bench 4.1 panel, five GPT-6.3 Astra attempts each, official job
  [4b30c4e8-e97e-5c34-9e4f-05dfc27246f6](https://hub.harborframework.com/jobs/4b30c4e8-e97e-5c34-9e4f-05dfc27246f6).
  The SHA-256 of research-frontier/test.txt is
  ece84f7dc1e86957835da9f2c4fd5e06a1d56cd47aa51af56f42e9363b61705f.
  After this plan is fixed, use the 11 corresponding development tasks only
  for mapping ATIF tool receipts to the same exit statuses. Record the mapping
  before scoring the 40. Use the pinned research-claude-bench grades reconciled
  to the job and detail records and agent_execution_us, with the original
  research-frontier identity hashes. If no valid exit receipts are present,
  report unavailability. Do not change the rule. Both panels overlap prior
  work on retry order and may overlap a separate study of polling.
* Check uniqueness, joins, binary outcomes and observed configuration. Report
  missing or conflicting model evidence and compare all complete, consistent
  tasks separately if needed. Keep the original fixed denominators. No
  convenient replacements or grade imputations. Report unavailable endpoints
  if grades or durations are incomplete. Never execute archive actions or
  inspect code, reasoning, patches or program output bodies. Release analysis,
  identifiers, digests and aggregate counters only.

## Observations and actions

Order visible shell responses by receipt position. Match a unique earlier
exec_command or write_stdin request by call ID in the same session. Ignore
ambiguous joins, count them, and record all coverage. A completed receipt is
an anchored Codex header with Chunk ID, Wall time, Process exited with code
and Original token count followed by Output, or an anchored wrapper with
Wall time and Output immediately followed by Exit code, Wall time and Output.
Use signed integer codes only. The analogous running notice carries no final
exit. Do not search a body for a marker or infer the fate of a session.
These text headers are observations, not privileged attestations.

For attempt i let H_i count nonzero exits among its last three completed
receipts. With fewer than three use all. With none set H_i to zero. Set
F_i = 1 if H_i is positive, zero otherwise. No duration, hidden check, task
identity, or second attempt data enter this first decision.

On each task enumerate all ordered pairs (i,j) of distinct attempts, equally
weighted. Start i. If F_i is zero return i. Otherwise pay for a clean fresh
solve j of the same original task without feedback. The primary rule returns
j unconditionally after a retry. Two prespecified alternatives also pay for
j on every such alert. One returns j only on a clear second attempt. The
other returns j only if H_j is strictly lower. Both keep i on ties.
Also compare the following controls.

* Return the first attempt. A timely-submission stop is identical on the
  primary panel given the prior result.
* Retry independently of observations at the observed retry fraction and
  always return j after a retry. Separately match expected solver time by
  setting retry probability to extra gated time divided by first-only time,
  if in [0,1]. Both are expected values, calibrated for accounting only.
* Always run both and keep the smaller H, preferring i on ties.
* A reliable immediate grade check retries exactly after a first failure.
  This infeasible reference returns every attainable pair success. Do not
  use its decisions in a deployable rule.

## Accounting and evidence

The primary endpoint is the change in the fraction of returned successes
over first-only in Zero2Repo. Report gained and displaced successes, alert
frequency, successes by flag, task variation, lost opportunities relative
to the reliable check, attempts, total serial solve time, mean time per
request and total solve seconds per returned success. Charge all starts
including failures. Use integer microseconds and ratios of sums. Do not
equate times across harnesses, assign a price, or model verifier latency,
parallel service or workspace reuse.

For m attempts on one task with S passes, F alerts and A alerted passes,
check the primary pair numerator against F S minus m A. The equal-alert
tie rule should have the same numerator by symmetry. Test the positive
direction conditional on S and F per task by allocating S passes uniformly
to its m slots, independently across tasks. Convolve the integer weights
choose(F,a) choose(m-F,S-a) and report the exact tail probability for total
alerted passes at or below the observed sum. Use 0.05 for the single primary
directional test. This exchangeability diagnostic assumes slot symmetry.
It does not establish causality or population generalization.

For each cohort independently, resample whole tasks in file order with
replacement, paired across policies, 10,000 draws with Python
random.Random(342026).choices. Report one-based sorted ranks 250 and 9750
for changes in returned pass fraction and seconds per success versus first.
Count undefined ratio draws and withhold a ratio interval if any are
undefined. Report leave-one-task-out ranges for primary gains. A useful
productivity improvement requires lower observed seconds per success as
well as an accuracy increase. The transfer, alternatives and sensitivities
are descriptive. Do not select a rule on these results.

Repeat the primary comparison with the last 1, last 5 and all completed
receipts, with only direct headers, and with unrecognized matched receipts
treated as errors in sequence (still ignore known running notices). Verify
status extraction on the fixed panels with an independent header parser and
check policy accounting on exhaustive small synthetic panels. Record any
implementation exceptions and post hoc analyses explicitly.
