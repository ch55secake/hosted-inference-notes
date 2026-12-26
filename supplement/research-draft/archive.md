# Can a new filename predict a whole tool call?

26 December 2026 UTC. Internal plan before measuring the test transitions.
Paper 14 has already established counts, token totals and an end-of-file
retry rate on this corpus. The question here is different. On development,
8,506 successful file creations with a following shell request included
7,758 instances of an especially common command shape in a coarse textual
classification. We have not measured the test rate. The exact criteria
below are stricter. No outside registration.

## Population

Use [the existing SWE-rebench OpenHands selection](../research-toolrounds/README.md).
There is one outcome-independent trajectory per issue, 1,605 development
and 4,701 test issues in disjoint repositories. The primary denominator
is all assistant turns in the test split. A second denominator is their
total generated tokens under the [static Qwen serialization](../research-toolrounds/qwen.py).
Keep all failed tasks, final replies, long histories and nonmatches.

## Trigger and prediction

Read structured records as data. After a single file creation by the
editor with exactly command, path and nonempty text, require a matching
tool ID, a literal success acknowledgment for the path, and a following
assistant reply. Trigger only on a plain ASCII Python filename directly
inside a single project folder under /workspace. Both folder and stem
start with a letter, digit or underscore, with only those characters,
dots and hyphens thereafter. A path in a different shape is ineligible.

Predict the next assistant completion in the static serializer including
the end token. The candidate has no prose, has one existing shell tool
call, and its command changes into that parent directory and invokes
python on just the basename. It has no other fields. This is a string
comparison. No archive command, function, code, template or path is ever
evaluated. A match is never permission to dispatch anything.

## Outcomes

Report exact equality of the complete token streams given a trigger, the
fraction of all turns matched and their share of all generated tokens.
Report mismatches, including the number with a nonempty assistant preamble,
and how much of the reply prefix is shared. Compare with the common tool
and command syntax alone, stopping before the directory name. Use a
standalone encoding of that prefix, as an actual drafter would.

For a draft of length d, an answer of length n and common prefix k, an
ideal greedy block verifier can supply min(n, k + 1) tokens, including a
first divergence, in one verification step. Compare the maximum reduction
in serial decoding steps against the syntax-only control. Separately
consider a conservative verifier that accepts only a complete answer
including the end token. Charge one block for every trigger and all n
serial steps on every miss. Show sensitivities to a block costing 1, 4,
8 or 16 ordinary token steps. These are hypothetical steps. The recorded
model could have sampled, and no claim of speed, billing or repair quality
follows from an archived match.

Use paired repository resampling, with all issues of a selected repository
and all their events kept together. Use 10,000 draws with replacement
and seed 261219. Give marginal central 95% intervals on exact matches per
trigger, per turn, and matched output share. Use order statistics 250
and 9,750. Report any undefined draws. Test the mechanism separately
using local models on reduced, inert contexts. That test will have its
own plan and denominators.
