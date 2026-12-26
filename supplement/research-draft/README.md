# Predicting the next action from a created file

After a successful Python file creation, predict a complete reply using
the directory and basename. The [historical comparison](archive.md)
checks a particular serialized shell request. The [local timing
experiment](design.md) asks a separate question. Given a shorter history
and four typed tools, how long does the model need to produce its own
choice when it can verify a proposed action in one block?

No code in a trajectory or generated call is run. A match gives no
permission to dispatch a tool. The tabulated measurements contain
lengths, counts, digests and decisions. No scripts or completions from
the dataset are redistributed.

## Historical evidence

| Quantity | Held-out OpenHands trajectories |
| --- | ---: |
| Issues in 1,473 repositories | 4,701 |
| All assistant replies | 299,479 |
| Eligible creation receipts | 25,144 |
| Entire replies matched, including the end token | 23,607 |
| Share of eligible replies matched | 93.89% |
| Share of all replies matched | 7.88% |
| Share of all generated tokens matched | 1.59% |

The [main results](archive-test.json) count every trigger. A missed
draft still incurs a verification step under the proposed cost model.
[An independent parser](independent.py) checked exact matches without
using the tokenizer. Real sampling choices are unavailable.

[Three further populations](transfer.md) show why an argument match
can overstate coverage. On SWE-smith, 21,919 of 30,097 actions had the
predicted arguments. Of those matches, 16,285 also had prose. The two
Open-SWE-Traces cohorts contributed another 124 and 169 matches. Every
one of the 293 included a nonempty reasoning field. The
[external census](external.json) makes no inference about speed or
complete reply equality.

## Check the observations offline

Run from this directory with Python 3.11 or newer and assertions enabled.
The toy verifier test uses the CPU when MLX is installed. It skips that
one optional test when the dependencies are absent. All other commands
in this section use the standard library.

```sh
set -e
python3 -B -m unittest test_transitions test_block test_timing
python3 -B archive_score.py dev  | cmp - archive-dev.json
python3 -B archive_score.py test | cmp - archive-test.json
python3 -B transfer_score.py | cmp - external.json
```

Each row in `events-*.jsonl` stores the repository and issue digests,
assistant turns, generated tokens and a list of observations. One entry
stores the turn index, answer and proposal lengths, common token counts
for the full and static proposals, and the assistant prose indicator.
[The counter](archive_score.py) also matches totals against paper 14.
The transfer ledger stores an agent label and the ten counters in
[the external scorer](transfer_score.py), one row per issue.

## Rebuild the historical ledgers

Follow the [archive setup](../research-toolrounds/README.md#reproduce)
using Python 3.13 and `uv`. The main trajectories and the two transfer
datasets suffice. No repository checkouts are needed. The download
[manifest](../research-toolrounds/inputs.py) pins each source by revision
and checksum. Use a working copy of this directory and an empty data
directory. Budget about 5 GB before the local model downloads.

```sh
set -e
export PYTHONDONTWRITEBYTECODE=1
data="$(mktemp -d)"
work="$(mktemp -d)"
uv run --no-project ../research-toolrounds/inputs.py "$data" --parts main smith recent
for split in dev test
do
    uv run --no-project transitions.py "$data" "$split" "$work/events-$split.jsonl"
    cmp "$work/events-$split.jsonl" "events-$split.jsonl"
    uv run --no-project independent.py "$data" "$split"
done
uv run --no-project transfer.py "$data" "$work/external.jsonl"
cmp "$work/external.jsonl" external.jsonl
uv run --no-project contexts.py "$data" "$work/packets"
cmp "$work/packets/contexts.json" contexts.json
```

The [context builder](contexts.py) uses the successful creation and
receipt, excluding earlier localization repositories. It checks only
the role of the following message. The file text remains in the private
packets. The [manifest](contexts.json) records hashes of the derived
inputs. These are projections of histories, with a new goal and tool
set. The historical next action is never the local grading target.

## Run the local comparison

Use the same Apple silicon MLX setup as
[paper 14](../research-address/README.md#reproduce-local-inference).
The model downloads require roughly another 8 GB. Both checkpoints
are verified locally. Perform generation only in a disposable copy.
The benchmark never invokes tools. It measures output tokens, their
agreement with direct greedy decoding and total elapsed time on one
machine. It gives no measure of whether a generated action was useful.

```sh
uv venv "$work/env" --python 3.13.15
py="$work/env/bin/python"
uv pip install --python "$py" --only-binary :all: -r ../research-address/mlx-requirements.txt
"$py" ../research-address/fetch_model.py "$work/model"
"$py" ../research-address/fetch_replication.py "$work/model2"
export HF_HUB_OFFLINE=1
"$py" -m unittest test_transitions test_block test_timing
shasum -a 256 -c pilot.sha256
"$py" dialog.py "$work/model" "$work/packets" > "$work/7.json"
"$py" dialog.py "$work/model2" "$work/packets" > "$work/4.json"
"$py" - "$work" <<'PY'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
observed = {k: json.loads((d / (k + ".json")).read_text()) for k in ("7", "4")}
assert observed == json.loads(Path("preflight.json").read_text())
PY
```

[The harness](benchmark.py) issues four requests per context in a
fixed randomized order. It writes an append-only journal. Use `--resume`
only with the same model, split, threshold, inputs and existing journal.
Each trial gets a new cache. [The verifier](block.py) either accepts
all proposed tokens or rewinds and decodes again. The guard checks
the smallest top-two logit gap across every draft position. It is an
empirical precaution. Equality against actual greedy generation must
be checked on every paired record.

## From pilot to test

The [development result and implementation choice](live.md) explain
the one-logit guard and the difference between the two serializers.
The development run uses [benchmark.py](benchmark.py) with the original
wrapped draft. Use [live.py](live.py) for evaluation. It looks up the
[fixed format for each model](final/forms.json). The script below keeps
new logs and scores outside the supplement. Keep the published
development decisions in place. Using new ones to select the serializer
would define a new experiment. [forms.py](forms.py) regenerates the
fingerprints from both local tokenizers when its destination is empty.

```sh
set -e
shasum -a 256 -c live.sha256
python3 -B -m unittest test_forms test_allocation
for split in dev test
do
    driver=benchmark.py
    if [ "$split" = test ]; then driver=live.py; fi
    for size in 7 4
    do
        if [ "$split" = test ] && [ "$size" = 4 ] && [ "$(python3 -B allocation.py)" = 0 ]
        then
            continue
        fi
        model="$work/model"
        if [ "$size" = 4 ]; then model="$work/model2"; fi
        log="$work/raw-$split-$size.jsonl"
        "$py" "$driver" "$model" "$size" "$split" "$work/packets" "$log" --margin 1
        "$py" - "$split" "$size" "$log" > "$work/score-$split-$size.json" <<'PY'
import json, sys
from timing import prepare, score
split, size, path = sys.argv[1:]
pairs, _ = prepare(path, size, split, 1.0, release=True)
print(json.dumps(score(pairs, 1.0), indent=2, sort_keys=True))
PY
    done
done
```

Timing depends on hardware, competing work and the choice of kernels.
Development used both models. The [time allocation](resources.md) reserves
the full evaluation set for the primary model and sets the second
model’s count from the end of the first run. Reuse the saved receipt
for new runs. For each reader, the prompt order is fixed by the case
keys. A new call need not return identical tokens on another machine.
