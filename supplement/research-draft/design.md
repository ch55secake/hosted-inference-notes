# Does verifying an entire action speed up local generation?

26 December 2026 UTC. The [archive](archive.md) describes the frequency
of a transition. This is a separate local experiment with different
models, shorter contexts and a typed interface. Neither study supplies
authority to use a tool. All results end in inert token sequences.
No archive-supplied command, script or template is run. The model’s
own chat template formats the input. A generated argument is never executed.

## Contexts

Use the same archive split and literal creation-success pairs. Exclude
repositories in the 96-file study or either part of the 201-file ranking
study. Use only the creation record and its receipt, requiring a following
assistant role. Choose from Python files of 200 to 3,000 characters that
contain the literal text `print(` and have at most 800 characters of leading assistant
prose. Apply the [scope filters](contexts.py) to the repository, path,
text and prose. Select one by seeded digest per repository. In a separate
digest order take up to 24 development and 192 test repositories with
unique content. Verify content disjointness and publish the digests.
The test selection uses no next action, grade or reply features. The
aggregate archive match rate is already known.

There are 1,276 possible contexts in 221 development repositories and
5,670 in 942 test repositories after filtering. We retained 24 and 192.
The preceding file text, path, assistant preamble and success receipt
come from the selected record. A fixed system message, short user goal,
and four typed tool descriptions replace the earlier history. The
candidate calls the Python checker with the new file path. The original
archived next action is never used to judge a model. The outcome is
whether each decoder returns the same tokens as greedy generation on
this new conversation. The [prompt builder](dialog.py) contains every
constant. The [preflight](preflight.json) records lengths and hashes
for each model. Its 17-token static draft ends immediately before the
directory-specific tokens. It is a true token prefix in every context.

## Pilot and study

Two local models use the four-bit weights and environment of paper 14.
Run the engineering pilot on the development contexts only. Use the
pilot to check that the verifier can restore caches, that the shorter
candidate is competitive and that the complete draft has support.
Evaluate a one-logit minimum margin as an empirical guard against changes
in rounding when block and single-token kernels differ. Any changes to
this limit or implementation will be recorded before test inference.
The pilot uses one set of paired calls per model. No results enter
the test estimand.

For each test context use a fresh cache per condition and a seeded order
within file. Compare the MLX LM library loop, a direct greedy argmax
loop, verification of the static 17-token syntax, and verification of
the entire action including the stop token. Reject a draft if any token
disagrees or any position fails the margin check. On rejection discard
every newly appended cache entry and decode from the original prefix.
No partial credit for a long prefix. After accepting syntax alone,
generate the remaining tokens with the same serial loop. Include lengths
up to the 64-token limit and any incorrect or malformed generation.

Use Qwen2.5-Coder-7B as primary and Qwen3-4B as a separate transfer.
The main comparison is full proposal against direct greedy on total
time for all 192 requests, including prompt formatting, tokenization,
prefill, draft construction and verification, fallback and detokenization.
Exclude model loading, warm-ups, source retrieval and any outside action.
Also report decoding separately from prefill and compare against the
library and static syntax baselines. Include synchronization of the
library's separate stream, which pipelines an extra decoding step. The
static syntax check consumes all 17 predictions and then resumes serial
decoding. The ideal prefix accounting in the archive includes a bonus
prediction which this live control does not use. Require exact token agreement with
the direct loop on all 192 pairs and a positive lower confidence bound
on time savings for a favorable primary result. Report any differences
from the library reference explicitly.

Intervals will use 10,000 paired bootstrap draws of the 192 contexts
in fixed key order with replacement, seed 261219. Use the 250th and
9,750th ordered reductions in total time. Compare conditional acceptance
and miss times descriptively. A block that rejects still costs time.
Single-machine effects, changing load and numerical drift limit transfer.
These timings cannot estimate hosted bills or the archive model’s speed.
