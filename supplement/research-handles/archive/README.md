# Reading a view by its row labels

This supplement isolates the token cost of identifying a row in **one
specified display**. In a replay of 62,632 archived views, a dictionary
of local row labels saved 12.81% of wrapped view tokens on Qwen3-Coder
and 0.38% on o200k_base, relative to unpadded absolute decimal numbers.
A spreadsheet column label captured most of the Qwen saving. On o200k,
local decimal numbers were within 124 tokens of the dictionary over the
entire sample.

## What a label means

The host must bind a selection to its original file identity, revision,
view ID and label encoding through a trusted typed channel. The reader
has a single job, to return a literal label from that view. The host
keeps the label-to-source mapping and checks the revision before lookup.
[labels.py](labels.py) gives a pure example. A missing or stale binding,
unknown label, wrong type or row without a source address fails. The
host attaches the originating binding to the reply. A label alone cannot
detect a binding error. A subsequent file action would also need its
own revision and permission checks.

These local labels give up direct access to absolute line numbers.
They do not provide a way to interpret traceback locations, perform
line arithmetic or refer to an earlier view in free-form text. Among
34,144 repeat views of the same path in a history, 31,876 start at a
different number from the preceding view of that path. A local decimal
answer such as `"2"` can refer to a different absolute line on each.

## Cohort and comparisons

The [local plan](protocol.md) and [file digests](frozen.sha256) preceded
the new scoring run. The earlier [archive study](../../research-toolrounds/README.md)
had already used this test split to measure padding costs. This is a
follow-up on those histories. [Development profiling](development.json)
included 21,951 eligible views with a median of 31 rows, a 95th percentile
of 278 rows and a maximum of 1,413.

Use the previous study's one-run-per-issue sample from Trofimova et al.'s
[Nebius OpenHands trajectories](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories/tree/35455389ab51bf5e2306bfd436ef72d0f98bf882)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The test split
covers 4,701 issues in 1,473 repositories with 299,479 assistant turns.
Of 62,640 tool messages starting with the numbered read header, four
lacked a next assistant consumer and four failed the body format check.
Leave those eight and every other message unchanged. A view requires a
paired single editor call with a matching path, ID, numbered header,
consecutive decimal labels, tabs and final newline. Re-padding the
compact baseline must restore the entire archived result.

The 44,419 ranged and 18,213 whole-file responses contain 4,058,122
display rows. Keep all rows for this *size* measurement. The 1,536
responses containing a clipping marker and 15,927 whole-file responses
with an empty last row may contain non-source material. The archive
alone cannot certify the source mapping of those rows. An actual host
must withhold addresses for fragments or phantom rows. The separate
live study uses its own source-verified displays.

Replace only the label before the first tab. The primary baseline is
the unpadded absolute decimal text in the archive. Local decimals count
from 1 within each view. Spreadsheet columns use A through Z, then AA,
AB and so on. The [dictionary](../labels.txt) contains 551 two-letter
and 896 three-letter uppercase strings in length and lexicographic order.
Each tokenizes separately as one token on each encoder. For overlong
views the dictionary strategy falls back to compact absolute labels.
The test maximum was 1,062 rows, so every view fit. The host does not
send the dictionary to the model.

## Fixed comparisons

[measure.py](measure.py) restores each transformed body to the compact
format before counting. Tokenize the complete Qwen-wrapped message with
its original path header. The second encoder applies o200k_base to the
same strings as ordinary text. The [test JSON](test.json) contains all
paired counts, character sizes, costs and context thresholds.

| Labels without an extra instruction | Qwen tokens | o200k tokens | Characters including path, excluding wrapper |
|---|---:|---:|---:|
| Compact absolute | 48,572,160 | 42,886,904 | 164,758,164 |
| Local decimal | 47,180,781 | 42,725,883 | 163,366,785 |
| Spreadsheet | 42,567,906 | 42,815,572 | 161,246,974 |
| Dictionary | 42,349,636 | 42,725,759 | 162,601,449 |

The dictionary saved 6,222,524 Qwen tokens (12.81%, 95% interval
12.67–12.95%) and 161,145 o200k tokens (0.376%, 0.306–0.454%).
It shortened 61,024 Qwen responses and 4,940 o200k responses. The others
tied. Against spreadsheet columns it saved 218,270 Qwen tokens. Against
local decimal it shortened just two o200k responses. Each interval
uses 10,000 paired repository resamples, pooling counts within a draw,
seed 261226.

For all four formats in every measured response, the difference in
isolated label costs predicted the exact difference in wrapped tokens.
When the tokenizer segments every nonempty label separately between LF
and tab, the label must take at least one token. The dictionary achieves
that conditional minimum. A format that changes separators, allows token
merges into the body or omits some labels lies outside the comparison.

The following instruction inserted immediately after the path header,
including its final LF, cost exactly 16 tokens on both encoders.

```text
Labels identify rows in this view only. Copy a label to select its row.
```

| Dictionary instruction | Qwen view saving | o200k view saving | Qwen warm saving | Qwen cold saving |
|---|---:|---:|---:|---:|
| None | 12.811% | 0.376% | 2.505% | 3.085% |
| First encoded view per issue | 12.656% | 0.200% | 2.469% | 3.039% |
| Every encoded view | 10.748% | −1.961% | 2.144% | 2.649% |

All savings here are relative to compact absolute. The warm no-note
interval is 2.439–2.570%. The largest Qwen input now fits 65,536 tokens
in 91 of 820 previously over-limit histories and 32,768 tokens in 72
of 4,341. No decoding reserve is included. With the note on every view,
7,656 Qwen responses grow, as do 58,771 o200k responses.

## Exploratory choice with an explicit instruction

After scoring the fixed comparisons, [adaptive.py](adaptive.py) tested
a rule requiring only the first number and visible row count of a
consecutive display. For Qwen count the rows at or above 10, then 100,
then 1,000 and so on, and add these counts. For o200k use 1,000,
1,000,000 and so on. These sums count the decimal tokens above one
per label because the encoders group digits in ones and threes,
respectively. When the sum exceeds 16 and the view fits the dictionary,
use dictionary labels and the instruction. Otherwise retain compact
absolute labels. The binding includes the chosen mode.

The [prior width counts](../../research-toolrounds/gutters.json) provide
an independent check. The six counts for one to six decimal digits are
228,657, 1,598,303, 2,070,017, 160,417, 704 and 24. Weight each count by
its digit length minus one to recover the no-note Qwen saving. Only the
last three counts contribute to o200k, giving 160,417 + 704 + 24 = 161,145.

Each encoder makes a separate choice. The [test results](adaptive-test.json)
verify each difference by re-encoding. Qwen switches 53,818 views,
saving 5,287,365 wrapped tokens (10.886%). O200k switches 3,531,
saving 88,779 (0.207%). No selected display grows. The rule reduces
modeled Qwen warm cost by 2.166% or cold cost by 2.676% relative to
compact absolute. Alternating modes may confuse a real reader.

## Direct comparison with original padding

The table uses the original padded observations and full token ledgers
as denominators. Padded responses used 56,687,652 Qwen and 51,002,396
o200k tokens. Each row compares final totals directly with those
baselines. Only the first row retains the original addressing convention.

| Final representation | Qwen view saving | o200k view saving | Qwen warm saving | Qwen cold saving |
|---|---:|---:|---:|---:|
| Compact absolute | 14.316% | 15.912% | 3.174% | 3.882% |
| Dictionary, no instruction | 25.293% | 16.228% | 5.599% | 6.847% |
| Dictionary, first view per issue | 25.160% | 16.080% | 5.564% | 6.803% |
| Dictionary, every view | 23.525% | 14.263% | 5.250% | 6.429% |
| Adaptive, instruction when switched | 23.643% | 16.086% | 5.272% | 6.455% |

Warm pricing assigns 1 to fresh tokens, 0.1 to repeated input and 4 to
generation. Cold pricing assigns 1 to all input. Full Qwen histories keep
all 64,442,459 output tokens and every turn. Only the observation format
changes from its first delivery. Each saved token reduces fresh input
once and repeated input once per later prompt. These are conditional
size estimates. Later recorded actions may rely on the original absolute
numbers. The calculation does not establish live selection accuracy,
actual billed savings, latency or task success. If view routing must
itself be transmitted, its tokens require a separate charge.

## Reproduce

The first two commands verify the saved results and synthetic routing
tests with only the Python standard library. To regenerate the JSON,
use a working copy, Python 3.12+, uv and the previous study's data
directory after `inputs.py "$DATA" --parts main`, `replay.py "$DATA"`
and `gutters.py "$DATA"`. The latter
also primes the tiktoken cache. All `uv` commands below use cached
dependencies. [measure.py](measure.py) checks the o200k vocabulary
digest before loading it. No model or archived command runs.

```sh
export PYTHONDONTWRITEBYTECODE=1
python3 -B test_labels.py
python3 -B audit.py
uv run --no-project --offline test_adaptive.py
STUDY=../../research-toolrounds
uv run --no-project --offline development.py "$DATA" "$STUDY"
for part in dev test
do
  uv run --no-project --offline measure.py "$DATA" "$STUDY" "$part"
  uv run --no-project --offline adaptive.py "$DATA" "$STUDY" "$part"
done
python3 -B audit.py
```
