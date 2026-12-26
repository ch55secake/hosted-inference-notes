# Paper 32 cost field clarification

Prepared on 2026-12-26, after the plan and before any held-out score
inspection. Development exposed multiple result records with the same
session-wide totals and different local usage. This affects pricing,
especially in the Opus code-writing task. In the medium-effort development
data, one example had 18 result records. Its top-level usage reports seven
output tokens while its aggregate reports 1,540,773. The cost convention
and decision rule in protocol.md stay fixed.

For Astra, reconcile the official normalized CSV with trajectory usage
and all final turn usage records. Use the export as primary on discrepancies,
and count them. For Opus, use the last result's modelUsage map once per
session. For each model in that map use inputTokens + cacheCreationInputTokens
as U, cacheReadInputTokens as R and outputTokens as O. Sum across recorded
models and distinct sessions of a run. This is measurement of the retained
attempt as a whole, including recorded delegated work. Use the project's
strict eligibility rule to screen models, including canonicalModel when
available. The all-label comparison prices all reported token categories with
the same rates regardless of any additional model.

Check for repeated versus varying session totals, use each session's final
snapshot, reconcile its summed costUSD with total_cost_usd, and record
nonconforming rows. Do not add repeated snapshots or overlapping assistant
messages. If the session aggregate is absent or incomplete, classify cost as
unavailable and disclose any affected complete triples. Report the alternative
cost one would get by reading the top-level usage fields as though complete.
Apply the same price to both views for comparison. Report this sensitivity
for dispatch and fixed schedules, including any change to the
lowest-estimated-cost effort. Report the distortion of summing all repeated
modelUsage snapshots as an additional audit. Compare published test costs
against both the standardized estimates and the final CLI cost, which may
use different rates. Disclose if differences remain unexplained.

The high Opus rate source is table_summary.json, SHA-256
57ae8411e379b8d92708a7efb68c8e3dcf65ef398720cf4871826a3a8832a8eb at
ac40dd689f25828c6a3eee3e6cc31164e13e316d in Kazuki1450/pb-traj-opus_5_5_high.
Use four dollars per million input including writes, 0.2 for reads and 20
for output throughout this model's replay. Preserve Astra's own published
rates. These prices are for transparent replay of recorded resource use.
