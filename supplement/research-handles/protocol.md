# Selecting one row in an issue file

26 December 2026 UTC. Local analysis plan before any model calls for
these issues. We know the earlier 96-file debugger study on Qwen2.5,
the archive's file requests and tokenization experiments, the numbers
eligible and the lexical results below. This sample is separate by
repository from the earlier debugger study. No independent registration.

## Question

When the next action only needs a pointer into the current view, can a
host spend fewer tokens on the labels without losing correct selections?
The host can map a reply to the original line in that exact revision.
This interface gives up direct use of the printed number as an absolute
source location. It does not support line arithmetic, independent file
revisions, traceback references or arbitrary pasted labels. A dedicated
typed action on a trusted, immutable view is required.

## Cases

- Start with the 1,351 held-out prefix-matched requests in the earlier
  [snapshot archive](../research-toolrounds/README.md). Select Python
  paths with simple characters. Exclude the 96 previous debugger
  repositories, and exclude copies of their files by raw digest. Require
  issue text of 50–5,000 characters, source of at most 500,000 characters,
  the scope checks in select_cases.py and sufficient distinct labels.
- Read the published SWE-rebench issue and reference patch at the
  matching base commit. Require exact old-side text for all patch hunks
  on the selected path including context. Mark every nonblank removed
  old line, including a line on the old side of a replacement. At least
  one must be in the complete lines of the fixed view. Pure additions
  therefore do not qualify on their own. A second parser verified every
  selected old-side line. Do not expose the patch to the model.
- One issue per repository in seeded digest order, choosing at most 144
  distinct files. Of 234 eligible records in 160 repositories, 144 are
  selected. All 144 have distinct normalized contents and distinct issue
  texts. The 65,126 displayed complete rows include 1,030 visible changed
  lines. Of the 144 cases, 64 have targets only in the head, 51 only in
  the tail and 29 in both. The right file and at least one visible
  target are supplied. These are localization questions conditional
  on that evidence, independent of whether a model could find the file.
- The model input writer consumes only path, issue, source and the
  snapshot identifier used to shuffle order. Check the identity of
  source fragments in all four variants. Use the same short clipping
  notice from the earlier study. Representative tasks will remain
  referenced by public revision, never by an executed patch.

## Interventions

- Use one user message with the same question and code for every arm.
  Each visible row begins with its label followed by a tab. No heading
  identifies an arm. The joined fragments receive an ellipsis with no
  address and do not advance relative labels. The exact prompt is in
  interact.py. All four modes select one visible row by copying its label.
- **Absolute** uses compact true line numbers. **Relative** numbers
  complete visible rows consecutively from one. **Column** uses the
  ordinary spreadsheet representation of that position. **Dictionary**
  takes the next string, by length then alphabetical order, of two or
  three uppercase ASCII letters that encode as one token in isolation
  in both the pinned Qwen and o200k_base tokenizers. The 1,447 entries
  are fixed before generation. They also encode as one token each in
  both local model tokenizers. Characters after the first tab must
  remain identical. Tab and newline positions in the source are fixed.
- Qwen2.5-Coder-7B-Instruct is the primary model. Use the Qwen3-4B-Instruct-2507
  replication separately. Use the four-bit MLX weights from
  research-address, greedy decoding, 16 new tokens and one independent
  conversation per cell. Shuffle the four arms within each file. Retain
  every result including stops, malformed outputs and abstentions. Two
  artificial warm-ups per model are excluded.

## Outcomes and costs

1. A strict hit requires the entire whitespace-trimmed reply to be a
   label from that view and the original line to be marked in the patch.
   A question mark is an abstention. All other misses and formatting
   errors count. Secondary analyses allow a single matching wrapper as
   specified in decisions.py, or an address within three original lines
   of a visible target. No text may be inferred from the expected labels.
2. The main comparison is dictionary vs compact absolute. Report total
   input tokens per strict hit, input tokens per start, changes in hits,
   discordant pairs, output tokens and generation time. A lower input
   total alone does not constitute more correct answers per token.
   Treat the cost-per-hit result as convincing only if the paired 95%
   interval for its reduction lies above zero and the observed number of
   hits does not fall. This is a study-specific standard for interpretation,
   with no blanket claim of noninferiority. Give the same comparisons to
   relative and column. At zero hits, report the ratio as undefined.
3. Use 10,000 percentile resamples of the 144 files, Python seed 261227.
   Use each sampled index for all four replies. State how many replicates
   have undefined ratios. Report models separately. Intervals describe
   variation among the sampled repositories. Other comparisons are
   descriptive. Time includes constructing the numbered view, chat
   formatting, prefill and generation. It excludes model loading,
   upstream file access, network service and patch execution.
4. A zero-call BM25 lookup using issue words and individual nonempty
   lines gives 22 exact matches, or 14 with one neighbor on either side.
   Taking the first nonempty row gives two, and the expected number for
   a uniform nonempty row is 2.77. These are fixed controls. No claim
   of repair correctness follows from selecting a changed line.

The [archive analysis](archive/protocol.md) re-encodes observations under
a separate protocol. The 144 local issues come from a subset of that
archive. Neither analysis is an independent estimate of production bills.
