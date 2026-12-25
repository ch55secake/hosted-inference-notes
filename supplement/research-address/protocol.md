# A debugger line selection exercise

25 December 2026 UTC. Frozen locally after deterministic file checks,
before any of these model responses. This is a separate follow-up to
the historical analysis in research-toolrounds.

**Question.** Will fixing a line label change a real coding model's
one-turn selection, and does trimming the padding undo the benefit?
The bug, the exact labels and the 96/192 vs 192/192 outcome of copying
them into insert calls are already known. No change in the model's ability
to interpret Python is needed. This experiment does not test repository
repair, assume that people expect an insertion, or require that a human
would choose a model for a task that a parser could answer exactly.

- Use the 1,351 prefix-matched test records from the historical study,
  one per eligible repository by seeded order. Restrict to parseable Python
  under 500,001 characters. Apply the exclusion expressions, visibility
  and uniqueness conditions in select_files.py. Exactly 605 records and
  342 repositories pass. Use the first 96 repositories by seeded order.
  In each file choose two uniquely named functions in seeded order, one
  with the signature and first substantive statement within the complete
  head lines, the other with both in the complete tail. Require the full
  first statement (including a compound suite) to be present. One question
  asks for both 1-based addresses, in a shuffled order. The target is the
  Python AST line number, after a possible leading string docstring.
- Use actual FileEditor renders from OpenHands SDK revision
  72acd635ccd02dbec55b1f03aedc106754f13646, original and patched. The
  third arm is patched with only left padding removed from the gutter.
  Keep source, full notice, file header and request fixed. Each arm gets
  its own complete prompt, no extra reading or execution tools. Report
  a zero as unknown. This tests a single possible use of a clipped view.
  The SDK notice recommends a new grep. A parser with the complete source
  and the names can solve the defined task locally without inference.
- Pinned MLX Qwen2.5-Coder-7B-Instruct 4-bit, greedy, 32 new tokens,
  exactly one response per arm and file. Standard chat template. Shuffle
  arms by file. Include every request, including formatting errors, zeros
  and any length stops. Record actual token counts. No provider billing or
  production speed claims. Two synthetic warm-up responses are separate.
- Primary outcome is **both numbers exactly right** as a JSON array
  of two integers. Leading/trailing whitespace accepted. Primary paired
  comparison is patched vs original, one observation per repository.
  Report wins, losses, a central 95% paired file bootstrap interval
  (10,000 resamples, seed 122596), and an exact two-sided sign test on
  discordant pairs. Also report head/tail separately, compact vs padded,
  zeros, format errors, and the number of wrong tail selections equal to
  the shown label of the desired statement. No threshold on input length
  chosen using model results.
- Strong control: translate the old reply through a table that maps
  displayed addresses to source rows for this exact snapshot. Reject
  the splice row and unknown addresses. This uses no oracle answer and
  no second model call. It is meaningful when an answer is relative to a
  single named display. A user who supplies an absolute line number, or
  an agent using other evidence, need not intend any such translation.
- These scores, including the control, will not be used to select the
  intervention. Report any other analysis as exploratory. Include enough
  information to verify the arithmetic without trusting a model grader.
