# Margin choice for the paired feedback study

26 December 2026 UTC. We have the [201 engineering checks](probe.jsonl)
and no model replies or search outcomes on the [new problems](../research-gate/membership.json).
This fixes one threshold for the proposed repeat and both models.
The [design](design.md) and [implementation](implementation.md) specify
the comparisons and decision rules. No calibration record enters the
new sample. The record is internal, without independent registration.

## Observation

All counts below come from the prior 7B study. There are 180 RunBugRun
and 21 HumanEvalFix feedback replies. Exactly 152 repeated their earlier
reply text and 200 permitted a draft. Compare full answers including
their wrappers. The historical ledgers verify text by digest. They
cannot establish equality of generated token IDs. A block matches
only when all greedy predictions agree with the proposed IDs including
the terminal token. The additional guard tests the smallest top-two
gap across those predictions after normalization.

| Required gap | RunBugRun accepted | HumanEvalFix accepted | Different earlier texts | Earlier output tokens covered |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 136 | 15 | 0 | 19,054 |
| 0.125 | 131 | 15 | 0 | 18,350 |
| 0.25 | 125 | 15 | 0 | 17,646 |
| 0.5 | 110 | 13 | 0 | 15,285 |
| 1 | 72 | 10 | 0 | 10,081 |
| 2 | 19 | 3 | 0 | 2,767 |

The [counter](calibrate.py) joins the engineering records to the
original requests by ID, input length, prompt digest, prior reply
digest and snapshot. The output-token column sums lengths from the
earlier ordinary retries in these accepted cases. The total was 24,842.
It cannot measure either latency or billed output savings.

## Decision

Fix a minimum gap of **0.5** for all new feedback trials. A separate
[next-action pilot](../research-draft/live.md) showed a block and a
serial reply disagreeing at a block minimum of 0.25. That trial
used another model, type of response and score implementation. We
choose the next tested gap above that observation. The 0.5 setting
still covers 61.53% of the earlier output tokens. Raising it to one
retains 40.58%. This is a compromise based on the engineering records.
There is no guarantee about numerical error or about transfer.

Require identical output token IDs, text and stop status against
ordinary generation on **every** new primary pair. Count all missed
drafts, including proposals ineligible for verification. Rejecting
the numerical shortcut never authorizes using a partial answer or
dropping the call from the measurement. The separate local repair
comparisons may change a rejected answer only through the specified
visible checks and confirmation. They do not enter this equality test.
