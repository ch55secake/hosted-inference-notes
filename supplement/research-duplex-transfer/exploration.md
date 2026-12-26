# Follow-up on numbered tool responses

26 December 2026 UTC. This analysis was added after the planned runner
comparison. It was motivated by a separate result in the model-traffic
pilot. It does not enter the decision in [the original plan](protocol.md).

Take the same records, exclusions, order and episode resets. Apply
[the paper 25 transform](../research-duplex/gutter.py) to tool responses
only. For a response ending with an incomplete line, only the earlier
complete lines can enter a run. The longest canonical run of at least
four labels replaces a sequence of label-tab prefixes with 13 header
bytes. Every other response costs one extra byte, even an error or
a one-byte response. Compare raw, split Zstandard levels 3 and 9 and
joint Zstandard level 3, each with and without folding.

Replay all five original arms against the fixed episode ledger. Independently
encode and check every transformed response. After each successful
transport check of the decoded bytes, invert any folded response and
require the original bytes. Keep integer charges by action and direction.
Use the same holdout rows for descriptive pooled byte ratios and counts.
No timing or new significance test. This follow-up does not model extra
network protocol state, CPU cost, changes to model inputs or real savings.
