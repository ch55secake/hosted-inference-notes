# Can request and reply share a compressor?

Each side of an ordered programming session sees the request and
the reply. A [paired implementation](duplex.py) keeps both a streaming
encoder and decoder at each endpoint. Both consume every message in
the same order. Each block crosses the connection only once. As an
alternative, keep the usual two streams and change how the next
numbered display is represented. The [line transform](gutter.py)
recreates the exact bytes including padding, tabs and any wrong
numbers. It is independent of the line-address correction in paper 14.

[Main plan](protocol.md) · [Checksums](fixed.sha256) · [Native transform](gutter_native.c)
· [Counter](score.py) · [Independent tool-runner question](../research-duplex-transfer/protocol.md)

## Evaluation results

Across 4,701 episodes and 299,479 pairs, the [primary result](test.json)
is a reduction of 2.13% (95% repository interval 1.99–2.27%) in
total framed traffic against ordinary directional level 9. Under
the same directional level 9, folding the labels alone saved 5.08%
and reduced the byte count in every episode.

| Zstandard configuration | Original bytes | With labels folded |
| --- | ---: | ---: |
| Split level 3 | 215,382,596 | 204,285,464 |
| Split level 5 | 205,144,850 | 194,155,171 |
| Split level 9 | 196,134,703 | 186,179,196 |
| Shared level 3 | 205,285,095 | 191,963,181 |

The folded level 5 measurement comes from a [second pass](middle.json).
The six repeated conditions matched every original issue count and
every directional sum. Processing time differed across the two passes.
No estimate here represents a reduction in tokens or model requests.

## Check the measurements offline

Use Python 3.11 or later without optimization. No archive, model,
compiler or network is required. Tests use zlib, including synchronized
closure and malformed messages. On Python 3.14+ the tests require the
standard-library Zstandard module and run on both codecs. For a build
without that module, use Python 3.11–3.13 for the offline checks. Using the
native implementation requires building it first. The offline counter
does not rerun the timers.

```sh
set -e
shasum -a 256 -c fixed.sha256
shasum -a 256 -c paged.sha256
python3 -E -s -S -B -m unittest test_duplex
for split in dev test
do
    python3 -E -s -S -B score.py "$split" | cmp - "$split.json"
done
```

The first seven integers of each row in `dev.jsonl` and `test.jsonl` are
the repository ordinal, number of assistant turns, total plain request
bytes, plain reply bytes, record count for the chunked condition, requests
with a folded run and number of lines in those runs. Subsequent triples,
in [arm order](experiment.py), are framed request bytes, framed answer
bytes and elapsed nanoseconds. Counts include two closing records. The
score checks the turn count and repository grouping on every row against
the [next-action ledger](../research-draft/README.md). If a different
Python build rounds the final digits differently, the collection
verifier compares floating-point results with a small tolerance.

## Reproduce the exchange

Obtain the pinned main archive with the [paper 14 instructions](../research-toolrounds/README.md#reproduce).
Keep the extracted `dev.parquet`, `test.parquet`, `tools.json` and
`tokenizer_config.json` in the same directory. The [extractor](stream.py)
uses the static Qwen serializer. The first evaluation sort exceeded the
2 GB database memory limit with zero records emitted. The [paged reader](paged.py)
uses the same order with eight smaller sorts. Development used the
original reader. No message, template, command or patch in the dataset
is executed. Use a local pipe, avoiding storage of the expanded records.

Run from this directory with a C compiler, Python headers,
`compression.zstd`, and `uv` available. Measurements used CPython
3.15.3, Zstandard 1.6.0, zlib 1.2.12 and Clang 21.1.8 on Apple silicon.
The numeric sizes can vary between codec versions. Timing will vary.
In the example `DATA` is the archive directory and output stays in a
new working directory. The native and Python implementations must agree
on every transformed request. The measured code also checks all expansion
results and the matching output of both mirror encoders.

```bash
set -eo pipefail
work="$(mktemp -d)"
python3 -B native.py "$work"
export PYTHONPATH="$work"
export PYTHONDONTWRITEBYTECODE=1
python3 -B -m unittest test_duplex
for split in dev test
do
    uv run --no-project paged.py "$DATA" "$split" |
        python3 -B experiment.py "$split" > "$work/$split.jsonl"
    python3 -B - "$split" "$work" <<'PY'
import json, sys
from pathlib import Path
split, work = sys.argv[1:]
name = split + ".jsonl"
for old, new in zip(Path(name).read_bytes().splitlines(),
                    (Path(work) / name).read_bytes().splitlines(), strict=True):
    a, b = json.loads(old), json.loads(new)
    assert a[:7] == b[:7]
    assert [v[:2] for v in a[7:]] == [v[:2] for v in b[7:]]
PY
done
```

## Scope

This is an offline replay on non-secret research records. The transport
assumes ordered and reliable delivery, identical configuration at both
peers and fresh state for each episode. The short-chunk control assumes an externally known end
of reply, even for exact multiples of 128 bytes. The local length
header is framing only. It has no authentication role. Never mix private and
untrusted material in a shared compression context. The
[security discussion of RFC 9842](https://www.rfc-editor.org/rfc/rfc9842.html#section-9)
describes information leakage through compressed lengths. No trial
interacts with a hosted service or changes a model input.

## Extra intermediate setting

After examining the main results we [added one missing setting](middle.md).
The second pass also checks the shared stream packet lengths using a
single writer and reader. This repeats the same evaluation episodes.
For the offline result run `python3 -B middle.py | cmp - middle.json`.
To remeasure after building the extension and setting the variables
above, keep the original `test.jsonl` in place. The script rejects a
change to a repeated length, including for a different codec version.

```bash
set -eo pipefail
uv run --no-project paged.py "$DATA" test |
    python3 -B middle.py --measure > "$work/middle.jsonl"
```

## Additional verification

On the second pass a separate writer treats all directions as a single
ordered stream. Each packet length matches the corresponding charge
when the two peers take turns sending, including every block header and
both closing records. The shared sender and receiver still have to do
the extra work described in the paper.

For the remote shell and editor results, see the [tool-runner
supplement](../research-duplex-transfer/README.md). Its original plan
covers raw tool messages. The label transform on that collection is a
separate exploratory replay.
