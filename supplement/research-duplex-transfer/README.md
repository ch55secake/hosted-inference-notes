# Paper 25. How much does sharing a compressor save on tool traffic?

A remote sandbox can see shell and editor calls and their observations
without receiving model messages. We reconstructed such an ordered
exchange, retaining archived errors. One Zstandard history saved bytes in
every held-out episode. This test concerns byte counts for a hypothetical
protocol. There were no external requests, agent runs or timing measurements.

| Held out | OpenHands | SWE-agent |
| :--- | ---: | ---: |
| Episodes in repository holdout | 1,744 | 1,765 |
| Repositories, lowercased | 967 | 964 |
| Shell or editor calls | 78,109 | 74,334 |
| Calls paired unambiguously | 71,456 | 74,332 |
| Uncompressed bytes with headers and closing packets | 183,960,611 | 196,410,713 |
| Split Zstandard 3 | 40,370,100 | 42,207,778 |
| Joint Zstandard 3 | 37,701,976 | 39,672,458 |
| Pooled reduction | 6.609% | 6.007% |
| 95% repository percentile range | 6.468–6.754% | 5.881–6.134% |
| Split zlib DEFLATE 6 | 37,841,153 | 39,687,284 |
| Joint zlib DEFLATE 6 | 35,886,005 | 38,123,070 |
| Pooled reduction | 5.167% | 3.941% |

The [plan](protocol.md) preceded the compression replay. The original
endpoint uses unmodified tool content strings. [summary.json](summary.json)
covers both complete shards, repository holdouts, matched holdout tasks
and holdout episodes with no shell or editor omissions. It includes wins,
ties, losses, medians, class breakdowns, uncompressed bytes with and without
framing and the endpoint without closing packets. Independent streams and
joint replay use the same [transport](../research-duplex/duplex.py). Ratios
use sums of all bytes under each method. Percentile ranges use the paired
repository bootstrap in the plan. The samples overlap on 187 held-out
issues. The two estimates should be read separately.

## Reproduction

Run these commands here with assertions enabled. The archive-free checks
need Python 3.11+ and standard libraries only. Tests requiring Zstandard
use the Python standard library when available. The second command checks
the plan and shared library digests, validates both ledgers and recreates
the summaries including the specified 10,000 draws per harness.

```sh
python3 -E -s -S -B -m unittest discover
python3 -E -s -S -B reproduce.py
```

For the archive replay, place `openhands.parquet` and `sweagent.parquet`
under `DATA`. The [paper 14 selector](../research-toolrounds/inputs.py) can
download just those two files with `--parts recent`. The scoring commands
themselves use no network. The reader uses uv with Python 3.13 and
DuckDB 2.0.1 already cached, one DuckDB worker and a 2 GB memory limit.
For exact byte counts, the consumer uses CPython 3.15.3 with Zstandard 1.6.0
and zlib 1.2.12. Replace `python3` with the corresponding executable as
needed.

```sh
python3 -E -s -S -B reproduce.py "$DATA"
```

The script pipes the local extraction directly into the consumer. Its
temporary output contains integer arrays only. It checks the five
specified traffic policies against every field in the original ledger,
then compares the follow-up ledger byte for byte. To run only the planned
comparison in Bash or Zsh, choose a new
output file and use the following.

```sh
set -o pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
uv run --offline --no-project --python 3.13 extract.py "$DATA" |
  python3 -E -s -S -B replay.py new.jsonl
cmp new.jsonl ledger.jsonl
```

## Source and reconstruction

The source is [P0u4a, Open-SWE-Traces](https://huggingface.co/datasets/P0u4a/Open-SWE-Traces/tree/b2a38bbb486d2b42d0867bca0b217ae00e058799),
revision `b2a38bbb486d2b42d0867bca0b217ae00e058799`,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Only the first
training shard in each harness's `qwen38_flash_next/swe-rebench-v2/thinking-medium`
directory enters. Digests are pinned in [extract.py](extract.py).
The archives were previously used in other studies for unrelated
measurements. These derived ledgers count traffic under different
representations. They distribute no source lines, commands or observations.

[extract.py](extract.py) takes one assistant function call followed by
exactly one immediate tool message. It requires a nonempty call ID,
a JSON object argument string and nonempty string content, retaining
whitespace and errors. Functions are `execute_bash` (OpenHands), `bash`
(SWE-agent) and `str_replace_editor`. The receipt fields have no IDs.
A second pass works backwards from the eligible receipts. We compare
the ordered pairs byte by byte, including action category. Requests use
the actual function name, one LF and the untouched argument string.
Only one request is outstanding, so call IDs are omitted. The full
observation is the response. Both are UTF-8.

[replay.py](replay.py) starts fresh per policy and episode. It passes
one packet at a time, requiring the previous packet to have been checked
and accounted for before supplying another. Each decoder must recover
the exact payload and the second joint encoder must agree with its peer
on every packet. The first request has identical split and joint charges
for each codec. Tests check earlier packet bytes after modifying later
records and compare the two parsers across synthetic role sequences.

## Numerical ledger format

Each [ledger.jsonl](ledger.jsonl) line is one array in shard row order.

- Cohort (0 OpenHands, 1 SWE-agent), zero-based row ordinal, repository
  ordinal, issue ordinal and holdout indicator (0 or 1). Group ordinals
  are ranks of SHA-256 over UTF-8 lowercase repository names and task
  ordinals use the same ranking over repository, NUL and instance ID.
  Any repository in either initial 120-row format sample is omitted
  from both holdouts.
- Assistant messages, function calls, observations, runner calls excluded
  for a batch, missing unique observation or invalid content respectively,
  and retained shell, replacement and other editor counts.
- Five arrays, one per policy in raw, Zstandard split and joint, then
  DEFLATE split and joint order. Each array gives request and response
  wire bytes in pairs for shell, editor replacement, other editor and
  the two closing records. Four bytes of framing apply per record.
  Each closing record carries one byte before compression and is charged
  with its codec trailers. Every count is an integer.

[report.py](report.py) verifies ledger consistency and recomputes the
planned statistics. [test_transfer.py](test_transfer.py) also checks that
altering excluded prose, reasoning or a valid request ID cannot affect
the record bytes. Packet attribution is descriptive. Earlier history
affects each subsequent packet.

## Exploratory response folding

After scoring the fixed comparison, we added the [response-side
analysis](exploration.md). [fold.py](fold.py) first checks each original
ledger row. It then encodes each tool response using the main paper's
[numbered-line transform](../research-duplex/gutter.py). It checks
the chosen run, header and all retained payload bytes against a separate
implementation. Every accepted transport packet decodes to its exact
input, after which expanding the response must restore the original text
byte for byte. Requests remain unchanged. The one-byte escape on every
ineligible response is included.

Each [folds.jsonl](folds.jsonl) row gives the cohort and row ordinal,
then counts of folded responses and lines in two triples ordered by
shell, replacement and other editor. Its five remaining arrays use the
same packet layout as the planned ledger. They charge folded raw,
folded split Zstandard 3, folded joint Zstandard 3, original split
Zstandard 9 and folded split Zstandard 9. [fold_report.py](fold_report.py)
checks the mapping between the two ledgers and regenerates
[folds.json](folds.json) for the original holdouts. [test_fold.py](test_fold.py)
checks tie-breaking, missing final line feeds, width changes, ineligible
labels, synthetic binary records and independence from later responses.
The fixed plan and the follow-up note have separate digest files.

| Tool traffic after folding, bytes | OpenHands | SWE-agent |
| :--- | ---: | ---: |
| Uncompressed | 177,134,566 | 189,143,899 |
| Split Zstandard 3 | 37,688,867 | 39,284,719 |
| Joint Zstandard 3 | 35,065,516 | 36,803,160 |
| Split Zstandard 9 | 34,311,727 | 35,985,981 |
| For comparison, original split Zstandard 9 | 36,721,759 | 38,624,853 |

With the original messages joint level 3 cost 2.67% and 2.71% more than
split level 9. Folding the observations saved 4.51% and 4.72% for joint
level 3 relative to that same split baseline. The folded joint method
lost that comparison on 356 and 303 episodes with one tie per harness.
On folded messages, sharing at fixed level 3 reduced every episode's
wire size. Folded split level 9 sent the fewest total bytes. There is
no comparison of processing times for these tool messages.
