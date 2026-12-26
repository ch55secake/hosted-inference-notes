# Before opening the forty-task evaluation

26 December 2026. Amendment to [the frozen plan](protocol.md), after
a development-only inspection. The submitted-job endpoint stays fixed.
In the first 21 fetched development files for the configured Opus job,
four headers and every named agent step in each carried a 5.5 ID. We
also saw an Opus 5.6 session containing Haiku steps. We have seen the
development rewards and charges, the availability of 574 of 600
held-out price fields and the official job IDs. The amount and effect
of identity discordance in held-out trials are unknown. Acquisition
of additional files may run while this record is being made.

## What the fields mean

An official job describes what was requested. The Agent Trajectory
Interchange Format (ATIF) provides an agent model name and can give
a name on individual steps. Neither field is independent attestation
of serving weights. We cannot determine routing, fallback, logging
errors or model behavior from disagreement alone. Count named steps
with source `agent`, separately count unnamed steps. Compare strings
exactly, allowing only their documented provider prefix. Check the
harness name and version. Never inspect private reasoning. Use the
trial UUID as the acquisition key, not the ATIF session ID. Check for
duplicated sessions and body digests.

Classify by the first rule that applies.

1. Missing or unreadable trace.
2. Incompatible harness or version.
3. No named agent steps or no usable header.
4. Header and every named agent step match the requested model.
5. Header and every named agent step agree on the same other model.
6. Remaining records, including multiple names within a trace.

Report the full table by model and split. Keep the nonprimary
no-unnamed-step count and names of secondary models. Report eligible
coverage on each task. Publication contains identifiers and counts
without program text, tool contents or reasoning.

## Additional estimands

1. Keep the submission-based comparison of paper 30. Add a condition
   retaining only class 4 trials. For S and O use all task labels
   with at least one retained trial on each side. Compare all remaining
   cross-pairs on the same task, giving each task equal weight.
   Report missing tasks. Repeat with a matching header even if other
   named steps differ. Neither censored subset estimates what the
   omitted model would have returned.
2. Bound how strongly omitted attempts could overturn the order result.
   Keep all five slots per task. For every unconfirmed slot let the
   success vary over zero and one and the cost from zero through a cap
   of $25, $50, $100 or $200. The cap pertains to hypothetical
   replacements only. For a desired proportional reduction q, compute
   the worst value of (1−q) times O-first spending less S-first
   spending over all such assignments. Give the maximum cap
   supporting q=0 and q=0.10 and verify the formula against exhaustive
   endpoint enumeration. A sensitivity assumption is not a price bound
   on the service.
3. Give an independent price scenario at the two published standard
   Claude rates for fresh input, cache reads, short writes and output,
   using aggregate counts. Where the write counter is absent, bound
   the price between zero and all non-read input treated as writes.
   Use the one-hour write rate as a separate upper scenario. Keep
   submitted charges primary. Mixed models may explain discrepancies,
   and aggregate accounting can miss billing modifiers.
4. Report adjudication or raw grade discrepancies and calculate both
   directions of the order comparison with independent arithmetic.
   Report trial attempts separately from language model calls. Round
   only for display. Use the same seeded paired intervals on complete
   tasks in each sensitivity, always descriptive.

The development phase revealed possible identity problems and motivated
this audit. The study is neither independent of the archive nor a
validation of the models' internal implementation.
