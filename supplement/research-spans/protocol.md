# Exact edit history by reference

Internal protocol for working paper 26, 26 December 2026 UTC. This plan follows
the development pilot and precedes this analysis of the test split. It has no
outside registration. Paper 14 already reports the population and test counts.
Other studies have also used these trajectories. The new outcomes here are
encoding lengths, reconstruction results, and the cache calculations below.

## Cases

Use [the existing selection](../research-toolrounds/inputs.py). Take the
minimum SHA-256 trajectory ID per issue, stratifying by lowercased repository
name hashed into hexadecimal buckets 0, 1, 2 for development and all others
for evaluation. Include every issue in the denominator for trajectory costs.
Recheck the paper 14 match ledger and source digests. Reproduce the numbered
16,000-character prefix and clipping notice on the matched base snapshot.
After that display, require an adjacent single str_replace_editor call and
corresponding receipt with matching ID and exact path, command str_replace,
nonempty old_str and literal path-specific success prefix. Keep every case
where old_str occurs exactly once in the LF-normalized base, counting overlaps.

The previous study reports 582 cases among 1,605 development issues and 1,541
among 4,701 test issues. Never select on a codec result. An unexpected format,
validation failure or missing case stops measurement and must be disclosed.
Every edit uses its own copy of the same independent issue base. The archived
agent could have changed files between events. The snapshot need only reproduce
the clipped display and uniquely contain the literal search text. Record how
often the match extends beyond the prefix. No archived program or tool executes.

## Primary estimand

Compare the Qwen tokens in complete retained events under two fixed policies,
including unmodified assistant prose, the call, all wrapper text, the complete
unchanged tool result, and both roles' stop tokens and final line feeds.
The effect is one minus the ratio of pooled range-policy tokens to pooled
source-free policy tokens. We expect a positive effect. Also report the ratio
against the original wrapped event and the same comparisons on the assistant
portion alone. These measure exact replay lengths under the pinned
[serializer](../research-toolrounds/qwen.py), with no charge for the original
host envelope IDs and no change to any generated tokens. No model behavior,
compute, provider bill, or live-state equivalence is inferred.

At the receipt, minimize the wrapped assistant's Qwen length within a policy,
breaking ties in listed order. Use the same choices for all other prices and
the second vocabulary (o200k_base with ordinary text). Only the completed
event and base are needed. Include the full 256-bit binding in every range
record. See [codec.py](codec.py) for the exact format and [policy.py](policy.py)
for all menus.

* **Range** chooses literal replacement or a single replacement splice. Recover
  old_str from a half-open raw byte range in the base, bound to its complete
  raw bytes and exact path. The splice copies nonoverlapping equal prefix and
  suffix bytes from old_str, taking the longest common prefix of code points
  first, then the longest remaining common suffix. Supply the middle literally.
* **Source-free** chooses native, literal compact JSON, the same splice with
  literal old_str, ordered line-copy runs with literal old_str, or ASCII
  Base64 of a level-nine zlib stream of the JSON. The latter four use the
  same history envelope as range.
* Other reversible controls include using a range alone, using line-copy runs
  with the range, expanding a unique shortened quote with two context lengths
  against the bound source, and retaining only an exact copy of old_str out
  of band with its own full binding instead of a file. Count raw file or
  distinct old string bytes once per issue, excluding any lookup index.
  Also report selecting native as a fallback, adding range to source-free,
  and expanding to the complete file-backed menu. Ranges missing the binding
  are a sensitivity check only.
* A different comparator shortens the native literals by deleting the greatest
  total common context from both ends that keeps the search nonempty and
  unique, breaking ties by deleting more at the left. This generally changes
  the arguments. Check application and count raw disagreements separately.
  A second version keeps the original whenever raw application differs.

## Required audits

Read only inert structured data, with no path resolution from a message. Pin
the old snapshot with SHA-256 of ASCII edit1 plus NUL, the 8-byte big-endian
length of the UTF-8 path, the path bytes and the raw file, as unpadded URL-safe
Base64. Normalize CRLF and CR to LF only for the editor text. Offset checks
reject partial UTF-8 and split CRLF boundaries. Verify each packet survives
both tokenizer round trips. Decode it and require the exact original argument
JSON including field order and whitespace, prose and reconstructed message
with unchanged metadata. Compare application bytes for every reversible
variant under two explicit functions. The first replaces on normalized text
and encodes UTF-8. The second splices replacement UTF-8 directly into the raw
file at mapped byte coordinates. Both compare with the same operation on the
original arguments. The shortened literal comparison requires the first
equality and measures failures of the second. Neither represents a full editor.

## Whole-trajectory calculations

Reprice all original Qwen turns and verify the published baseline aggregates.
Let D be the native minus alternative retained assistant token count, r the
number of later assistant requests and L the original generated tokens beyond
the shared token prefix, through stop. Generations and receipts stay fixed.
For r positive, total input traffic saved is rD. Adopt relative weights 1 for
fresh input, 0.1 for reused input and 4 for output. Compare three hypothetical
exact-prefix schedules, counting a changed event at most once per turn.

1. Immediate conversion before the first later prompt, with only previous
   prompt inputs reusable, saves D + 0.1(r-1)D.
2. If generated tokens through stop were also reusable, subtract 0.9L from
   the first schedule. Adjust baseline fresh and reused totals by all
   nonfinal completions in each trajectory.
3. Convert one request later with prompt-only reuse. For r at least two,
   the saving is 0.1(r-1)D minus 0.9 times the lost prefix, consisting of
   L tokens, the inserted line feed, next prelude and next assistant header.
   For r below two this saving is zero.

All savings are zero for unchanged histories or no later request. Ratios use
full corresponding trajectory totals across all issues, including those with
no qualifying edits. The schedules assume unbounded history, exact prefix
reuse and no added instructions. Also price a one-time 128-token instruction
at the front of every issue, fresh once then reused on each later request.

## Uncertainty and development

Resample repositories with replacement, keeping their issues and all policy
measurements paired. Use 10,000 draws of the full number of repositories,
Python random.Random(261226).choices over SHA-256-sorted repository names.
Recompute pooled ratios and report sorted elements 250 and 9750, one-based,
for the primary contrast and selected comparisons. Secondary comparisons
are descriptive. Publish numeric ledgers at issue and event level without
archived text, plus offline tests and reconstruction instructions.

Development yielded 519,735 native, 472,414 source-free and 436,924 range
tokens over the 582 wrapped events. Two shortest textual contractions differ
on raw byte splicing. The first two cache schedules saved weighted units for
range whereas the late rewrite lost units. Publish the evaluation even if
any comparison reverses. [protocol.sha256](protocol.sha256) pins this plan,
measurement, choices, prior-study code and development ledger.
