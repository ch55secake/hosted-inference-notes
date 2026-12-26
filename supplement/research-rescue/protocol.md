# Held-out plan for deterministic patch submission

25 December 2026, 23:50 UTC. Internal freeze after development. This is a
retrospective analysis of the [SWE-TaskFlow release](https://huggingface.co/datasets/JetBrains-Research/SWE-TaskFlow-SWE-Bench-Pro-Trajectories/tree/a5ec6ad8428715a689ee62cf7cef82334773c958/data/single_prompt).
No independent preregistration service or prospective endpoint experiment is
claimed. The local checksum manifest pins this plan, the scripts, the two
earlier partition notes and the development aggregates.

## Population and choices already made

Use all single-prompt runs. Rank 700 issue IDs by the SHA-256 partition in
[split.md](split.md). Development used the first 140. A public dataset viewer
showed rows for ranks 93 and 378 during source verification. Per [note.md](note.md),
exclude rank 378 from primary estimates and include all 560 in the Terra
sensitivity. Apart from this preview, we have checked the full archive for
schema, issue identities, row and missing-field counts only. The upstream model
means were known. Repeated runs and models share tasks.

Development included exploration of cheaper-model agreement, issue cost and
patch size as signals to escalate between models. The apparent agreement of
cheap edits had little advantage over the stronger agent on the same issues.
The fixed three-step submission protocol instead exposed an opportunity to
replace a predictable terminal action. We explored writer syntax, patch scope,
inspection success, displayed bytes, format errors and read-only suffixes in
development. We selected GPT-5.6 Terra because it responded consistently to
the terminal protocol. We know the same rule can fail on other models.

## Fixed comparisons

The assignment consists of exactly one attempt per original row. Baseline
retains every attempt, failure, no-tool response and recorded API call. Metric
of interest is API calls per task that passes the upstream verifier. Every
replay is conditional on an unchanged prefix up to intervention, fixed external
grading of the submitted artifact, and the ability to return to the unchanged
agent after a declined check. Validate the same immutable artifact that will be
sent. Three tools remain separate. Delegating structural inspection or exact
dispatch to the harness is an explicit change in who performs the work. It
requires authorization and does not establish that a semantic review took place.

* **Primary — preview on Terra.** Only after a successful literal tracked-file
  writer and the next successful inspection displays an admissible complete
  patch, dispatch the contractual final command if the artifact still equals
  the displayed bytes. Exact code is in guard.py. Credit calls only if the
  original final command was next, allowing intervening verified no-tool errors.
  Charge any other possible artifact change as a lost pass with zero saved calls.
  A nonterminal case with the original submitted bytes displayed can either
  fall back or return those bytes, so receives zero savings and no lost pass.
  A useful gain here requires at least 2% fewer calls per pass at the conservative
  endpoint, no more than 0.5 percentage points of possible lost pass rate, and a
  positive lower 95% task-bootstrap endpoint on calls per pass.
* **Secondary — preflight on Terra.** After the same writer, the harness runs
  its own separate structural inspection, then executes the exact submit command
  if approved. The scorer accepts a direct read or infers a snapshot from a
  read-only suffix under ordinary isolated shell semantics, using audit.py.
  Charge changed artifacts as failures and unresolved activations as possible
  losses with zero savings. A useful gain requires at least 5% fewer calls per
  pass with at most 2 points of possible pass loss and a positive lower 95%
  task-bootstrap endpoint. Report this separately and identify skipped checks.
* Report the less restrictive successful-inspection header control, the
  no-tool-error-only variant, and the plain nonempty shortcut with and without
  a literal source-path filter. The last two are diagnostics that can admit
  out-of-scope changes. Show a hindsight ceiling removing the exact terminal
  request plus contiguous no-tool errors just before it. A bundle of all three
  shell commands is disallowed by the source prompts. An authorized deterministic
  three-step workflow can achieve the same resource use as preflight wherever
  their decisions coincide.
* Apply the same rules without tuning to GPT-5.6 Luna, GPT-5.4 mini and Gemini
  3.7 Flash. Report negative and inconclusive transfers. Do not infer effects in
  a following turn, a different interface or another task distribution.

## Accounting

Charge all recorded API calls. A missing verifier reward fails. Charge any
missing model cost from usage, or 250 calls and USD 10 if no ledger exists
(the latter is a stress convention). Keep the archive price column and a
second cost from replaying tokens at the frozen rates in score.py. This
includes released no-tool-response token counts even when the archive cost
omits them. No credit for unitemized token savings. Missing earlier infrastructure
attempts, local policy overhead and test compute are outside the ledger.
No endpoint latency claim. Keep all three responses of an issue in a cluster.
Use paired percentile bootstraps over issues and whole repositories, 10,000
draws, seed 26122503. Summaries are issue-weighted. Intervals describe variation
of the conditional bound under these resamples. They do not cover unmeasured
changes to the workflow, and repository counts are small. Include run-by-run
and leave-one-repository-out bounds on Terra.
