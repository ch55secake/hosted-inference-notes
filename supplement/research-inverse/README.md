# Can the Replacement Predict the Rest of an Edit?

Paper 22 studies a decoder that receives a file path and new text before
the search string. It proposes the remaining assistant tokens, including
the closing tags and stop token. It consults earlier numbered reads and edit
receipts for the same path. No repository checkout, model weights or tool
execution is involved. The numeric ledgers contain no paths, source code,
tool commands, assistant text or reasoning.

## Results

The [primary plan](protocol.md) and [streaming decoder](decoder.py) were
fixed on development before scoring this prediction on the evaluation
repositories. The [evaluation results](results-test.json) include all
13,362 triggers, even the three unexpected continuations. Earlier work
studied other questions on this archive. There was no outside registration.

| Main comparison | Attempted | Exact suffixes | Exact tokens | Positions with ideal partial credit |
|---|---:|---:|---:|---:|
| Same start, replacement width | 10,697 | 2,615 | 426,223 | 1,463,234 |
| Primary rule | 10,697 | 5,273 | 1,058,153 | 1,404,199 |
| Alternative fallback, post hoc | 10,697 | 5,641 | 1,101,719 | 1,536,203 |

The primary improvement in complete matches is 19.89 percentage points
per trigger (95% repository interval 18.64 to 21.15). The matched tokens
are 1.64% of all 64,442,459 output tokens. Fixed width recovers more
positions if all common prefixes and a first mismatch prediction can be
kept. The [post-hoc breakdown](extension-test.json) explains the reversal.
The alternative uses replacement width only if there is no matching
boundary pair. On this sample, restricting the primary rule to pairs
retains 95.84% of its exactly matched tokens while avoiding 3,643 attempts.
None of the calculations measures wall time, charges or repair quality.

We then fixed a [second plan](transfer.md) before measuring the alternative
on new repositories. Neither harness had a first call with the original
path-first prefix. With the command and new text first, we had to predict
both old text and path in order. The alternative matched 1,055 of 4,699
OpenHands triggers and 657 of 2,510 SWE-agent triggers. Its paired
differences from the original rule were small and both intervals included
zero. The [transfer results](transfer.json) count raw ordered arguments.
They make no inference about original token IDs or serving latency.
Revealing the path retrospectively is a separate diagnostic.

## One correction after the main plan

The pinned tokenizer applies Unicode normalization form C (NFC). The
[locked scorer](measure.py) checked whether a decoded target could be
found as contiguous whole lines in a raw earlier display. On evaluation
this diagnostic assertion stopped the first run because a raw string can
differ in UTF-8 bytes while giving the same normalized token IDs. The
[published evaluator](evaluate.py) therefore projects each complete
display to NFC **after** the proposals have been chosen, solely for that
occurrence diagnostic. It verifies equivalent IDs with the pinned
tokenizer and compares the unchanged fields against the original scorer
on every record where the original assertion passes.

All 5,003 development records were byte-identical. On evaluation, 13,355
records agreed with the original scorer. The seven exceptions were from
one issue. The change raised the retrospective occurrence count from
9,739 to 9,746. Separately, a literal suffix check found that 7 of 5,273
token-perfect proposals differed from the raw recorded suffix, leaving
5,266 raw matches. See [the Unicode counts](unicode-test.json). The
prefix detector, history for retrieval, search, proposed IDs, target
IDs and inclusion rule are unchanged. Use evaluate.py to regenerate
both splits. The preserved measure.py alone stops at the original check.

## Reproduce offline

Use Python 3.12 or later with assertions enabled, from this directory.
These commands use the standard library and the adjacent paper 14
supplement. They need neither data downloads nor the Python token library.

```sh
set -e
python3 -B -m unittest test_inverse test_transfer
python3 -B verify.py
```

The [verifier](verify.py) checks the release and plan digests, validates
that all event ledgers contain only unsigned integer arrays, recalculates
the main, post-hoc and external estimates including paired bootstraps,
and reconciles the recorded independent audits. The audits themselves
require the archive to rerun. To reproduce individual summaries use

```sh
python3 -B score.py test | cmp - results-test.json
python3 -B extension.py test | cmp - extension-test.json
python3 -B transfer_score.py | cmp - transfer.json
```

## Rebuild from passive public data

The [paper 14 manifest](../research-toolrounds/inputs.py) fixes the
revisions, checksums and main selection. Use an empty data directory
for the optional download step. The two transfer shards are the recent
part. Provide several GB of free space. The reference run used CPython
3.13, DuckDB 2.0.1 and tokenizers 1.0.1. Processing uses one thread.

```sh
set -e
export PYTHONDONTWRITEBYTECODE=1
DATA="$(mktemp -d)"
uv run --no-project ../research-toolrounds/inputs.py "$DATA" --parts main recent
```

For a local copy, set DATA to the directory containing dev.parquet,
test.parquet, tokenizer.json, openhands.parquet and sweagent.parquet.
The remaining steps can use uv's --offline flag if the pinned packages
are already cached.

```sh
set -e
export PYTHONDONTWRITEBYTECODE=1
work="$(mktemp -d)"
uv run --no-project test_tokenizer.py "$DATA"
for split in dev test
do
    uv run --no-project evaluate.py "$DATA" "$split" \
        "$work/events-$split.jsonl" "$work/unicode-$split.json"
    cmp "$work/events-$split.jsonl" "events-$split.jsonl"
    cmp "$work/unicode-$split.json" "unicode-$split.json"
    uv run --no-project audit.py "$DATA" "$split" > "$work/audit-$split.json"
    cmp "$work/audit-$split.json" "audit-$split.json"
done
uv run --no-project transfer.py "$DATA" "$work/transfer.jsonl"
cmp "$work/transfer.jsonl" transfer.jsonl
uv run --no-project audit_transfer.py "$DATA" > "$work/transfer-audit.json"
cmp "$work/transfer-audit.json" transfer-audit.json
python3 -B verify.py
```

The [independent main audit](audit.py) uses structured fields and a
separate exhaustive line search with no tokenizer or Qwen serialization.
The [external audit](audit_transfer.py) checks cohort membership and
decisions from a separate parser. Both operate on strings as inert data.
No action, command, generated code or retrieved template is evaluated.

## Reading the ledgers

The two events files are sorted by repository and issue digests. Ordinals
replace identifiers. Each issue record gives repository ordinal, issue
ordinal, assistant turns, output tokens, replacement operations, operations
with the expected four ordered keys, turns with interior stops and an
array of triggers. Each trigger gives the following fields in order.

| Zero-based position | Meaning |
|---|---|
| 0 to 2 | Message index, complete turn length, emitted prefix length |
| 3 to 5 | Expected suffix framing, affirmative adjacent edit result, identical old and new text |
| 6 to 8 | Prior primary display, whole-line occurrence after NFC, equal line counts |
| 9 to 10 | Tokens wholly inside old text, direct structured field agreement |
| 11 to 12 | Syntax-only draft length and common prefix length |
| 13 to 22 | Proposed length and common prefix length for primary, ends, prefix, width, n-gram, fixed, copy, reads, creates, stitched |

A zero-length proposal is an abstention. A terminal hit requires both
lengths to equal the turn length minus the emitted prefix. A cap uses
the proposed length alone. A miss pays for verification and full serial
fallback in the complete-only scenario. The partial scenario recovers
the common prefix plus one target prediction, capped by the remaining
output. Repository draws preserve all issues and all triggers together.

The external ledger stores harness (0 OpenHands, 1 SWE-agent), common
repository and issue ordinals, turns, first editor calls, first replacement
calls and triggers. Each trigger stores message index, kind (0 path first,
1 command first), target shape, path guess availability, path correctness
and three groups of flags for proposals, ordered hits and retrospective
path-disclosed hits. Within each group the order is primary, fixed and
alternative. Transfer draws are separate by harness because they overlap
each other on 174 issues, while both exclude the main repositories.

## Data credit

These are derived counts from Trofimova et al.'s
[SWE-rebench OpenHands archive](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories/tree/35455389ab51bf5e2306bfd436ef72d0f98bf882)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)),
the public [Qwen tokenizer](https://huggingface.co/Qwen/Qwen3-Coder-480B-A35B-Instruct/tree/9d90cf8fca1bf7b7acca42d3fc9ae694a2194069)
and P0u4a's [Open-SWE-Traces](https://huggingface.co/datasets/P0u4a/Open-SWE-Traces/tree/b2a38bbb486d2b42d0867bca0b217ae00e058799).
