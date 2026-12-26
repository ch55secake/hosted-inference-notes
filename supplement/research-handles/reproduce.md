# Rebuild the issue displays and local calls

For the historical context cost study use the [separate archive guide](archive/README.md).
This guide reconstructs the controlled selection experiment. All public file
contents and patches are read as data. No repository program or historical
command is executed. The question packets contain only the path, issue,
source and the case key used to shuffle the display order. Reference lines
and patches never enter the model request.

## Source material

Start in `supplement/research-handles`. Follow the [input guide](../research-toolrounds/README.md)
to produce `matches-all.jsonl`, `source/`, `tokenizer.json` and the two
SWE-rebench task parquet files in `DATA`. That guide pins the
[Trofimova et al. trajectory archive](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories/tree/35455389ab51bf5e2306bfd436ef72d0f98bf882)
and [public issue data](https://huggingface.co/datasets/nebius/SWE-rebench/tree/89cdfbab4ab1bd8f5a658bb212d1b63624f4f881).
Use an absolute path. The original repository files retain their terms.
Use a fresh directory for the new data. The `uv` commands below require
network access until the specified dependencies and tokenizers are cached.

```sh
set -e
here="$(pwd)"
export PYTHONDONTWRITEBYTECODE=1
work="$(mktemp -d)"
uv run --no-project select_cases.py "$DATA" test "$work/handles"
(cd "$work/handles" && shasum -a 256 -c "$here/packets.sha256")
uv run --no-project check_gold.py "$DATA"
uv run --no-project dictionary.py "$DATA/tokenizer.json" | cmp - labels.txt
python3 -B baselines.py "$work/handles/tasks.jsonl" | cmp - positions.json
python3 -B test_handles.py
```

The membership and position records allow evaluation without fetching any
source. The full regeneration compares every hunk on the input path
with the base file. [check_gold.py](check_gold.py) independently parses
each selected patch with `unidiff`. The dictionary uses
[Qwen3-Coder-480B-A35B-Instruct](https://huggingface.co/Qwen/Qwen3-Coder-480B-A35B-Instruct/tree/9d90cf8fca1bf7b7acca42d3fc9ae694a2194069)
and [o200k_base](https://github.com/openai/tiktoken).

## Tokenizers and inference

These optional steps require Apple silicon and enough space for the two
four-bit MLX models. Both fetchers verify each downloaded file. To reuse
identical local directories set `py`, `model7` and `model4` and skip the
installation block. See the earlier [model guide](../research-address/README.md)
and [replication guide](../research-address/replication.md).

```sh
uv venv "$work/venv" --python 3.13.15
py="$work/venv/bin/python"
model7="$work/model"
model4="$work/model2"
uv pip install --python "$py" --only-binary :all: -r ../research-address/mlx-requirements.txt
"$py" ../research-address/fetch_model.py "$model7"
"$py" ../research-address/fetch_replication.py "$model4"
```

Check the chat templates and token counts first. These commands do not
load the model weights or generate answers.

```sh
export HF_HUB_OFFLINE=1
"$py" prompt_audit.py "$model7" "$work/handles/tasks.jsonl" | cmp - prompts-7.json
"$py" prompt_audit.py "$model4" "$work/handles/tasks.jsonl" | cmp - prompts-4.json
```

Run one generator at a time. Each model has a separate log of 576
requests. The `--resume` flag checks completed rows if a run stops.
Generation is local. All time and answer comparisons use the resulting
records. The computer, software version and concurrent load can affect
them. Scoring below calls the Python interface directly so that it writes
no data into the checkout.

```sh
for size in 7 4
do
    model="$model7"
    if [ "$size" = 4 ]; then model="$model4"; fi
    log="$work/handles/raw-$size.jsonl"
    "$py" interact.py "$model" "$work/handles/tasks.jsonl" "$log"
    "$py" - "$log" "$size" > "$work/handles/results-$size.json" <<'PY'
import json, sys
from pathlib import Path
from analyze import evaluate
print(json.dumps(evaluate(Path(sys.argv[1]), sys.argv[2]), indent=2))
PY
done
```

The release pass in [analyze.py](analyze.py) preserves only answers
matching the strict or secondary label grammar. It retains hashes, timing,
cost and failure classification for the others. It checks prompt length
and digest on each request, and keeps every failure in the denominator.

## Checking model identity

Both tokenizers give identical input fingerprints on these tasks. An
unchanged prompt digest therefore cannot detect a change of weights
during a restart. Keep separate journals. Before running or resuming
a specific model, verify the files at the intended model path with
`"$py" ../research-address/checkpoint.py "$model" "$size"`.

For the published runs we observed each launch command during
generation, checked every file under its model path and recorded a
digest of the complete rows written up to that point. The
[manifest](runs.json) links that partial journal to the final journal
and its 576-request published ledger. The model association is an
experiment record. The public checks verify the snapshot manifest,
generator and ledger digests. They cannot infer which model produced
the text. An independent check of the partial journal also needs the
private raw log.

```sh
python3 -B ../run_identity.py handles
```

The 7B run was stopped after 551 complete rows. The file ended on
a complete record with 551 distinct issue and display pairs. We checked
the model files again and used `--resume` for requests 552–576.
The two warm-ups ran again. The intervening pause and any partial work
on the interrupted request are outside the sum of completed times.
No completed answer was regenerated.

## Independent tally

[recount.py](recount.py) decodes labels, joins decisions to the
reference addresses and rebuilds the counts from numeric records.
The optional raw check reconstructs file-wide BM25 ordering and
identifier occurrences using a separate implementation. The private
journals include complete answers. Their hashes must agree with the
releases for this check. A new model run can differ.

```sh
python3 -B recount.py | cmp - recount.json
python3 -B recount.py --raw "$work/handles" | cmp - recount.json
```
