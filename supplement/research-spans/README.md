# How much does it cost to remember an edit?

Working paper 26 measures the history of a completed coding-agent edit.
A trusted host can reconstruct both arguments from a bound byte range and
a replacement splice. Its ability to recover the call does not tell us
whether a model can use that representation. All results are archival
counts or explicitly specified simulations. No archived action is run.

## Results

The [planned evaluation](protocol.md) covers the 1,541 post-view edits
already identified in paper 14 on the 4,701 evaluation issues. The main
contrast counts complete assistant events with the original editor
receipts. The two policies use the same archived calls and choose the
shortest permitted Qwen assistant record at the receipt. The same choices
are retained for o200k. All ten bound or self-contained packets restore
all calls exactly, including serialized argument order and whitespace.
The two unbound diagnostics also reconstruct on the supplied matching base.

| Policy | Assistant Qwen | With receipt Qwen | With receipt o200k |
|---|---:|---:|---:|
| Native | 743,994 | 1,464,594 | 1,422,030 |
| Shortest of five self-contained records | 598,503 | 1,319,103 | 1,263,238 |
| Bound range with literal or spliced replacement | 484,188 | 1,204,788 | 1,138,352 |
| Retain old text separately by digest | 467,606 | 1,188,206 | 1,131,005 |
| Shorten native literals and change the arguments | 485,227 | 1,205,827 | 1,163,068 |

The range reduction against the best of the five self-contained options
per edit is 8.67% of complete events, with a 95% paired repository interval
of 7.95% to 9.37%. It is 17.74% against native events. On 332 events the
self-contained control is shorter. In an exploratory check with a compact
positional grammar available to both policies, range saves 9.94%.
The [held-out summary](summary-test.json) and [additional checks](diagnostic-test.json)
store exact totals, policy choices and percentile intervals.

The range method binds both path and entire raw file with one full digest per
record. The alternative using only a distinct copy of old text per issue
uses 815,785 bytes of side storage versus 23,487,196 bytes for one full file
per affected issue. Neither charges for a lookup index. These alternatives
depend on different external state. The case for ranges is strongest if a
versioned file already exists.

With immediate conversion, exact reuse of previous input prefixes and
weights of 1 for fresh input, 0.1 for reused input and 4 for output, the
range method saves 0.0641% across all 299,479 requests. If generated
tokens were also reusable the saving falls to 0.0200%. Waiting one extra
request raises the cost by 0.0267%. The [dated correction](erratum.md)
explains the change to the third sensitivity and quantifies its effect.
The frozen calculation and its correction both remain available. The
primary comparison uses only the complete event lengths.

## Verify offline

From this directory, keep its sibling [research-toolrounds](../research-toolrounds/)
at its original relative path. Use Python 3.12 or later with assertions
enabled. This step needs only the Python standard library.

~~~sh
set -e
python3 -B -m unittest test_features test_compact
python3 -B verify.py
~~~

[verify.py](verify.py) checks the release, protocol and amendment digests,
validates the integer-only ledgers, recomputes the summaries including
10,000 paired bootstrap draws on each split, and reconciles direct prefix
replay with the corrected formulas. Add `--quick` to skip resampling.
Reconstructing the raw records themselves requires the source data below.

The synthetic tests include exhaustive short-string contraction, stale
bases, Unicode boundaries, CRLF and CR, repeated matches, deletion,
positional formats and direct token-list comparisons across 250 random
histories and three cache schedules. The additional compact grammar and
line-alignment tests are exploratory.

## Rebuild from passive inputs

The [paper 14 supplement](../research-toolrounds/README.md) fixes the
public trajectory, issue, file, schema, tokenizer and SDK inputs. Its
`inputs.py` supplies the archive revisions and digests. Snapshot availability
can change. Reconstruction stops on an unavailable pinned input or failed
checksum. Use a working copy for the optional download stage since
`coordinates.py` regenerates its adjacent summary. Set aside several GB.

~~~sh
set -e
export PYTHONDONTWRITEBYTECODE=1
DATA="$(mktemp -d)"
uv run --no-project ../research-toolrounds/inputs.py "$DATA" --parts main files
uv run --no-project ../research-toolrounds/snapshots.py "$DATA"
uv run --no-project ../research-toolrounds/coordinates.py "$DATA" "$DATA/matches-all.jsonl"
export TIKTOKEN_CACHE_DIR="$DATA/vocabulary"
uv run --no-project --with tiktoken==0.14.0 python -c 'import tiktoken; tiktoken.get_encoding("o200k_base")'
~~~

For a prepared data directory, use `DATA` with `dev.parquet`, `test.parquet`,
`matches-all.jsonl`, `source/`, `tools.json`, `sdk_constants.txt`,
`tokenizer.json` and `tokenizer_config.json`. Set `TIKTOKEN_CACHE_DIR`
to the populated cache. [measure.py](measure.py) verifies the o200k file
before opening the encoding. The source ledger SHA-256 is
`4be93e28dcc2fdd9b7d0b898700e0818b1d7170628e7ffa22b00b7e9cab6fff4`.
All paths used for snapshot reads are digest names from this vetted ledger.

The reference run used CPython 3.13.15, zlib 1.2.12, DuckDB 2.0.1,
tokenizers 1.0.1 and tiktoken 0.14.0. A different zlib implementation
can change the compressed control. With the packages and vocabulary
cached, regenerate the four ledgers offline in a fresh directory.

~~~sh
set -e
export PYTHONDONTWRITEBYTECODE=1 RAYON_NUM_THREADS=1 OMP_NUM_THREADS=1
export TOKENIZERS_PARALLELISM=false
work="$(mktemp -d)"
uv run --offline --no-project example.py "$DATA"
for split in dev test
do
    uv run --offline --no-project measure.py "$DATA" "$split" \
        "$work/events-$split.jsonl"
    cmp "$work/events-$split.jsonl" "events-$split.jsonl"
    uv run --offline --no-project audit.py "$DATA" "$split" \
        "$work/events-$split.jsonl" "$work/audit-$split.jsonl"
    cmp "$work/audit-$split.jsonl" "audit-$split.jsonl"
    python3 -B score.py "$split" "$work/events-$split.jsonl" "$work/summary-$split.json"
    cmp "$work/summary-$split.json" "summary-$split.json"
    python3 -B diagnostics.py "$split" "$work/events-$split.jsonl" \
        "$work/audit-$split.jsonl" "$work/summary-$split.json" \
        "$work/diagnostic-$split.json"
    cmp "$work/diagnostic-$split.json" "diagnostic-$split.json"
done
~~~

The example uses only invented source text. [audit.py](audit.py) shares
the selection and Qwen rendering with the measurement. It checks both
range packets with an independent decoder and byte map. It checks the
shortest literal choice at the chosen deletion length and one larger,
using the downward closure in the paper. It then constructs the actual
token-ID prefixes for affected issues and compares consecutive prompts
under each schedule. It also tests additional positional encodings and
a line-aligned contraction. This replicated all schedule charges over
49,368 affected evaluation requests. It does not test the live editor.

## Record and state contract

[codec.py](codec.py) implements a trusted history data format. It performs
no path lookup, writes no repository files and invokes no editor. The caller
must supply the exact immutable base bytes and matching path. The reference
combines a domain marker, path length, UTF-8 path and raw bytes as documented
in the [protocol](protocol.md). Verification rejects a changed base or
incorrect range. A digest checks the base only. This experimental decoder
assumes host-generated input, including a trusted compressed stream.

Every source-backed edit in one issue is evaluated against the same
base, independently. The editor display verifies the clipped prefix.
A matching search may extend beyond it. No check establishes the
entire historical working tree or replays intervening mutations.
[cohort.py](cohort.py) defines the selection. [policy.py](policy.py)
defines the fixed choices including the original cache sensitivity.
[accounting.py](accounting.py) applies the documented arithmetic correction.
The internal protocol was set after the 582-case development sample.
Earlier work already reported the test population. There was no outside
registration. Byte-length subgroups and the [compact grammar](compact.py)
are additional diagnostics.

## Reading the numeric ledgers

Each `events-*.jsonl` line is a nested integer array for one issue.
Rows are sorted by repository and issue digests and carry no archive
identifiers, paths, source text, messages or commands.

| Issue positions | Meaning |
|---|---|
| 0, 1 | Zero-based repository ordinal and assistant request count |
| 2 to 5 | Fresh, reused, generated and nonfinal generated Qwen tokens |
| 6, 7 | Assistant header tokens and indicator for a verified source display |
| 8, 9 | Later same-path calls and nonempty successful candidates |
| 10, 11 | Raw bytes charged for the issue base and list of eligible events |

| Event positions | Meaning |
|---|---|
| 0 to 2 | Zero-based assistant turn, number of future assistant requests and next prelude length |
| 3 to 5 | Wrapped receipt Qwen and o200k counts, generated Qwen tokens |
| 6 to 9 | Old and new UTF-8 bytes, old and new code points |
| 10, 11 | Left and right character counts deleted in the shortest search |
| 12, 13 | CR in raw match and mismatch under shortened raw splicing |
| 14, 15 | Extends beyond verified prefix and first copy of this old text in this issue |
| 16 | Measurements by representation in `codec.ALL` order |

The 14 representations in order are native, literal JSON, inline splice,
inline line runs, compressed JSON, range with literal, range with splice,
range with line runs, bound short quotation, separate old text with literal
or splice, unbound range with literal or splice, and shortened native edit.
Each has six integers in order. They are assistant Qwen and o200k lengths,
joint event Qwen and o200k lengths, assistant UTF-8 bytes, and unmatched
generated Qwen tokens after the shared prefix. Weighted totals with suffix
`10` are in tenths of a unit. In each percentage triple the entries are
the point estimate and the two interval endpoints, all in percent.

Each `audit-*.jsonl` line refers to one affected issue in the same order.
It gives repository ordinal, request count, five direct charges, signed
input traffic savings and a list of event checks. The charges use native
and converted prompt-only reuse, native and converted generation reuse,
then delayed conversion with prompt-only reuse. Each event lists original
and shortest search alignment, left and right line-constrained deletions,
two line-constrained event lengths, a compact-format fallback flag, pairs
of native, self-contained and range event lengths, the line-constrained
raw mismatch flag and eight compact count pairs if supported. Every
pair uses Qwen then o200k. The compact order is inline then range, each
with literal, splice, line and lexical copies. All 2,123 events across
both splits were supported.
