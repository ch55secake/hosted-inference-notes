# From a confirmed repeat to a candidate edit

This note records implementation decisions made after the
[prospective plan](design.md), before using any model answers from
paper 18. It separates the time needed to reproduce a reply from
the optional work of finding a replacement.

## What is fixed

- [Enrollment](cohort.py) reconstructs the two first-response ledgers
  and checks them against the ungraded record of paper 18. It pairs
  every original failure on the 7B model and at most 96 on the 4B model
  in predeclared digest order. Each answer is checked against its
  recorded digest before preparing the feedback. Only the four displayed
  examples inform the failure message.
- The 7B prompt control appends “Your corrected program must differ
  from the previous code.” This changes the instruction. No scores
  or candidate from that condition enter verification.
- [Trials](paired.py) verify the entire snapshot, use separate caches
  for every request, and synchronize before starting, after prefill
  and after decoding. They include chat formatting, tokenization and
  detokenization. Candidate creation and cache rollback count against
  verification. On a miss, the ordinary loop starts at the last prompt
  token, with no accepted portion of the draft retained. The verifier
  checks that every cache layer has its old logical length. The backing
  memory can still hold the discarded bytes.
- The public decision ledger includes a digest of the complete sequence
  of returned IDs, including any stop. It also includes the digest of
  decoded text with the terminal token removed. A comparison checks
  both digests, output length and termination. The engineering pilot
  compares only the recorded text. It cannot establish token identity.

## Secondary policies

For a confirmed copy, retain the already-computed block logits, remove
the winning token in each row and take the largest remaining score.
Use the framework's ordinary argmax tie rule. Compare normalized scores,
with the subtraction of the best two values done in single precision.
Ignore the terminal position for edits. Sort the remaining positions by
smallest gap first, then increasing position. Replace one token, keep
all subsequent token IDs and decode the complete alternative. This
measures the model's preference at the change point alone. It does
not measure the likelihood of the retained suffix.

Skip out-of-range replacements and special token IDs. Parse the same
optional code fence as the original grader. Exclude empty programs,
the original, duplicates, replacement characters, null characters and
strings containing either boundary of a special token. Stop at 192
distinct proposals. Generating these variants includes score extraction,
ranking, detokenization and filtering on every accepted block. The local
edit policy pays that extra time even if a repeated reply passes the
fresh example check and none of the alternatives needs execution.

A [common restricted worker](variants.py) tries either these variants
or the [paper 15 tree grammar](../research-mechanisms/decoder.py).
The latter requires a valid submitted program with at most 600 syntax
nodes. It takes up to 192 mutations and renders each one as Python
text before testing. Both rules skip duplicate or unbuildable programs.
Both stop at the first spelling passing the four visible examples, after
three local timeouts, or when the list ends. Each check has 25 ms.
A one-second outer timeout includes worker startup and discards the
result on interruption. Counts of attempted variants are lower bounds
when a killed process cannot report its progress. This is a common
first-success rule. Paper 15 counted multiple survivors for a different
policy and could continue searching after the first visible pass.

The [selector](select_replies.py) checks every distinct raw reply
once per problem. It shares the result on identical responses and
charges the example check to every policy using it. It requires a
second, separate confirmation of any local success with the same
spelling and a fresh 250 ms visible budget. A failed confirmation
leaves the model reply in place. The additional search time includes
the worker and the overhead of that confirmation. The two searches
are alternatives. A request never receives credit for a hidden
success that would require trying both.

## What constitutes a completed run

Each launch marker fixes the trial number, task, condition, snapshot,
prompt packet and threshold before measurement. Reopening an incomplete
log without explicit recovery fails. The digest of that ordered launch
journal is independently reconstructed from the per-record attempt
counts. Report any excess launches. Timings cover only trials that
completed, excluding toy warm-ups and recording the separate journal
outside the timer. A warm-up is run for each condition at startup.

The [reserved evaluator](audit_retry.py) verifies the selection and
raw file digests for both models before reading the separate grade file.
Every selected program is checked once per problem and model, with a
second audit at twice the time limit. The [offline counter](summarize.py)
links the selected digest to its own visible and reserved outcome. The
comparison prices a serial policy, including the feedback worker, model,
example check, extra proposal work and confirmation where applicable.
It excludes the already incurred first request, hidden grading, loading,
queueing and network time. Actual inference includes all conditions.
The alternative search policies reuse the same recorded model responses.

A [synthetic client](test_paired.py) checks first disagreement, stop
position, ties, rollback and launch interruption. [Ledger tests](test_decisions.py)
exercise unchanged text with changed tokens, successful and overfitted
edits, a missing grade and a charged miss. The optional
[worker test](test_workers.py) uses a small author-written addition
example. A [full journal test](test_pipeline.py) carries the same toy
task through selection, release and both audit budgets and then changes
a launch marker to test rejection. Both checks require the same macOS
isolation as the live evaluator.
