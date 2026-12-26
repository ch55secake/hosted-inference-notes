# Line numbers after truncating a long view

The [OpenHands patch](openhands-line-addresses.patch) preserves the head
and tail and counts the line breaks hidden in the middle. It removes the
number on the row with fragments from both sides of the cut. Apply it only
to the [pinned revision](https://github.com/OpenHands/software-agent-sdk/tree/72acd635ccd02dbec55b1f03aedc106754f13646)
or review it against your checkout first. The upstream [MIT license](OpenHands-LICENSE)
applies to the OpenHands code. This is a research patch. Nothing here publishes
a change to the upstream project.

**A reread can agree at the wrong address.** In the [follow-up](neighbors.md),
the SDK showed lines 546–557 as 252–263. All twelve lines matched on
a fresh read. The original editor inserted after line 257. Both fixes
inserted after 551. This was a deliberately selected case on an unchanged
file. The [full counts](neighbors.json) distinguish duplicate code
from blank centers. The host can also [translate a selected label](translation.md)
when the exact view and revision are known.

[Selection](select_files.py) · [Files and targets](files.json) · [Actual
editor replay](render.py) · [Original results](before.json) · [Patched
results](after.json) · [Fixed model protocol](protocol.md) · [Checksums](frozen.sha256)

In the paired addressing check, 96 public files each supply one head and
one tail target. Asking the actual editor to insert after the number
shown next to each target put 96 of 192 markers at the expected address.
The patch put all 192 there. These are constructed operations on temporary
copies. The model follow-up uses these same files and targets.

The optional [compact display adapter](codec.md) restores exact gutter
spacing on demand. Its [tests](test_codec.py) also exercise the second
clipping limit in the SDK message serializer. The [archive replay](../research-toolrounds/README.md)
covers the larger set of 1,351 reconstructed issue views, with prior work
and data provenance.

In a separate post hoc check the [real SDK replay](full_sdk.py)
matched all 1,351 independently reconstructed views byte for byte in
the numbered body. Across both runs, the [original](sdk-before.json)
and [corrected](sdk-after.json) SDK put 0 and 1,347 markers at the
desired boundary for the 1,347 deliberately displaced tail targets.
These overlap the 96-file sample. The largest response with its original
header was 23,499 characters, below the second serialization limit.

A second implementation is available when the host can guarantee that
the reply selects one row of a specific view. [Host translation](translation.md)
keeps the output of the original editor. The [additional SDK check](sdk-translated.json)
verified that the original display digests were unchanged, every one of
583,449 complete rows resolved correctly and every join was rejected.
All 1,347 directed insertion probes landed correctly in the unmodified
editor with the translated arguments. This check reuses the same files.
Run `python3 -B test_translate.py` for the contract and aggregate tests.

## Qwen2.5-Coder model check

The [288 replies](live.jsonl) all wrapped the entire JSON pair in a
Markdown code fence. The [strict primary analysis](results.json)
therefore scored zero pairs across all arms. The
[separate format sensitivity](sensitivity.json) accepts exactly one
such fence. Every response counted. The transfer
[plan](replication.md) was fixed before inspecting these answers.

| Display or host operation | Strict pair | Pair after fence handling | Head | Tail | Input tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 0 | 0 | 32 | 0 | 578,906 |
| Translate the original pair | 0 | 16 | 32 | 36 | 578,906 |
| Corrected | 0 | 14 | 29 | 44 | 580,812 |
| Corrected, compact | 0 | 12 | 24 | 28 | 494,542 |

Each count is out of 96. Translation uses the original call and
the actual cut metadata. It presumes displayed coordinates on a
single known revision. For this exercise a parser supplied with the
full source can recover the targets directly. This is a test of a reader
using the given displays. It cannot measure repository repair success.

An [exploratory timing comparison](timing.json) measured the compact
call as faster than the original on every file, reducing total time by
14.71% (paired bootstrap interval 14.14–15.26%). Timing starts before
chat formatting and ends after generation. It excludes model loading,
source rendering and host-side parsing. The elapsed total divided by
correct pairs under the secondary rule was 34.9 seconds for corrected,
34.8 for compact and 30.6 for translation. These timings come from one
machine with other work running and do not predict hosted latency.

## Qwen3-4B-Instruct-2507 on the same 96 files

The [second reader](live2.jsonl) fenced 250 of 288 answers. All remaining
answers parse as strict arrays. [Correction](results2.json) gained three
strict pairs and lost none, a 3.13 percentage point improvement with a
paired interval of 0.00–7.29. Under [one-fence handling](sensitivity2.json)
the difference is 10.42 points (5.21–16.67). The two models see the same
questions. They supply no additional independent files.

| Display or host operation | Strict arrays | Strict pair | Pair after fence handling | Head | Tail |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 11 | 0 | 0 | 27 | 0 |
| Translate the original pair | 11 | 3 | 11 | 27 | 18 |
| Corrected | 15 | 3 | 10 | 27 | 18 |
| Corrected, compact | 12 | 1 | 5 | 28 | 14 |

Head and tail totals allow one fence. Compact calls were
[faster](timing2.json) than padded corrected calls on 95 files. Their
aggregate elapsed time divided by correct pairs allowing a fence was
54.1 seconds, compared with 32.1 seconds for padded correction and 29.2
for translation. Whether the faster interface is worth using depends
on which decisions survive.

## Independent checks

Run these commands in this directory with assertions enabled. The first
set uses Python 3.11 or later, no network and no inference. The strict
scorer checks each display digest for the original and corrected SDK
views, the 384 recorded marker positions, all response pairs and
the frozen experiment inputs. The sensitivity accepts one optional
Markdown fence. The [timing of that choice](sensitivity.md) matters.

```sh
python3 -B score.py --sdk-only
python3 -B test_codec.py
python3 -B score.py | cmp - results.json
python3 -B tolerant.py | cmp - sensitivity.json
python3 -B timing.py live.jsonl | cmp - timing.json
python3 -B score.py live2.jsonl | cmp - results2.json
python3 -B tolerant.py live2.jsonl | cmp - sensitivity2.json
python3 -B timing.py live2.jsonl | cmp - timing2.json
```

The frozen files record the question design, prompts, selection,
files, targets and both SDK receipts. The prompt, view and generated
token counts can be checked without generating answers using the pinned
tokenizer and regenerated displays. Replaying generation can differ
across hardware or MLX versions.

## Reconstruct the actual editor calls

The standalone checks above are sufficient to recompute the reported
arithmetic. To repeat the interventions, use a fresh temporary workspace,
Python 3.13, Git and uv. These commands download a large SDK and the 96
public snapshots. Fetched Python files are parsed as data. None is
imported. Keep the checkout and unredacted displays outside this project.

```sh
HERE="$PWD"
DATA="$(mktemp -d)"
SDK="$DATA/sdk"
INPUTS="$DATA/inputs"
RENDERS="$DATA/renders"
REV=72acd635ccd02dbec55b1f03aedc106754f13646
git init -q "$SDK"
git -C "$SDK" fetch -q --depth=1 https://github.com/OpenHands/software-agent-sdk.git "$REV"
git -C "$SDK" checkout -q --detach FETCH_HEAD
git -C "$SDK" worktree add --detach "$DATA/base" "$REV"
git -C "$SDK" apply --check "$HERE/openhands-line-addresses.patch"
git -C "$SDK" apply "$HERE/openhands-line-addresses.patch"
export PYTHONDONTWRITEBYTECODE=1 OPENHANDS_SUPPRESS_BANNER=1
(cd "$SDK" && uv sync --frozen --dev --python 3.13)
SPY="$SDK/.venv/bin/python"
(cd "$SDK" && uv run --frozen pytest -q --no-cov tests/tools/file_editor)
"$SPY" select_files.py fetch "$INPUTS"
"$SPY" render.py before "$DATA/base" "$INPUTS" "$RENDERS"
"$SPY" render.py after "$SDK" "$INPUTS" "$RENDERS"
cmp "$RENDERS/before.json" before.json
cmp "$RENDERS/after.json" after.json
OPENHANDS_AFTER="$RENDERS/after" OPENHANDS_SOURCE="$INPUTS/source" \
  OPENHANDS_SERIALIZER=1 "$SPY" -B test_codec.py -v
```

The patch applies to the file editor and one test module. Before
implementing the correction, the five new regression cases failed on
the stock module. With the change all 181 editor tests passed. The
SDK version is checked against the release wheels in
[release.py](../research-toolrounds/release.py). Direct model calls here
use the formatter's result. The optional transport test covers the
separate 50,000-character cut applied in the SDK message serializers.

To reconstruct sample selection or exercise the larger survey using the
actual SDK, first materialize the public ledger and files following
[the archive instructions](../research-toolrounds/README.md). Put the
path containing `matches-all.jsonl` and `source/` in `SURVEY`. Selection
writes into its own script directory, so make a fresh temporary copy.
The full SDK check added after the original protocol uses inert temporary
text copies, the historical paths solely as display strings, and one
marker after the last nonempty displaced tail row where one exists.

```sh
mkdir "$DATA/selection"
cp select_files.py "$DATA/selection/"
"$SPY" "$DATA/selection/select_files.py" select "$SURVEY"
cmp "$DATA/selection/files.json" files.json
"$SPY" full_sdk.py before "$DATA/base" "$SURVEY" "$DATA/before.json"
"$SPY" full_sdk.py after "$SDK" "$SURVEY" "$DATA/after.json"
cmp "$DATA/before.json" sdk-before.json
cmp "$DATA/after.json" sdk-after.json
```

## Reproduce local inference

Use an Apple silicon Mac. The study used the MLX Community four-bit
[Qwen2.5-Coder-7B-Instruct conversion](https://huggingface.co/mlx-community/Qwen2.5-Coder-7B-Instruct-4bit/tree/019cc73c45c770444708a6dd8690c66243cc5c80)
and a separate environment. The download step checks the model digests.
The inference command is local. Each new response is recorded as it
finishes. Use `--resume` on an interrupted run with the same inputs.

```sh
uv venv "$DATA/inference" --python 3.13.15
PY="$DATA/inference/bin/python"
uv pip install --python "$PY" --only-binary :all: -r mlx-requirements.txt
"$PY" fetch_model.py "$DATA/model"
"$PY" audit_prompts.py "$DATA/model" "$RENDERS"
"$PY" live.py "$DATA/model" "$RENDERS" "$DATA/live.jsonl"
"$PY" score.py "$DATA/live.jsonl"
"$PY" tolerant.py "$DATA/live.jsonl"
"$PY" fetch_replication.py "$DATA/model2"
"$PY" live.py "$DATA/model2" "$RENDERS" "$DATA/live2.jsonl"
"$PY" audit_prompts.py "$DATA/model2" "$RENDERS" "$DATA/live2.jsonl"
"$PY" score.py "$DATA/live2.jsonl"
"$PY" tolerant.py "$DATA/live2.jsonl"
```
