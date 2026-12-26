# Reproduce the ranking experiment

## Rebuild cases and check prompts

Use the [selection study's reconstruction steps](../research-handles/reproduce.md).
Stop after both prompt audits and retain the shell variables `DATA`, `work`,
`py`, `model7` and `model4`. The selection calls themselves are unnecessary.
The first cohort is the same set of 144 issues. These commands build
the extra 57 issues from the other partition, verify both packet digests,
and recheck the old lines with a second parser. Start in
`supplement/research-handles`, then change directories as shown.

```sh
set -e
uv run --no-project select_cases.py "$DATA" dev "$work/transfer"
cmp "$work/transfer/membership.json" ../research-ranking/transfer.json
uv run --no-project --python 3.13 --with unidiff==0.7.5 --with duckdb==2.0.1 \
  python - "$DATA" <<'PY'
from pathlib import Path
import sys
from check_gold import check
check(Path(sys.argv[1]), Path("../research-ranking/transfer.json"))
PY
cd ../research-ranking
here="$(pwd)"
(cd "$work" && shasum -a 256 -c "$here/packets.sha256")
shasum -a 256 -c frozen.sha256
first="$work/handles/tasks.jsonl"
extra="$work/transfer/tasks.jsonl"
"$py" preflight.py "$model7" "$first" "$extra" | cmp - preflight.json
"$py" preflight.py "$model4" "$first" "$extra" | cmp - preflight.json
"$py" -m unittest test_views test_stream
```

The per-request digests, input lengths and the complete label-to-token
map matched for both models. [The lexical checks](coverage.py) were
added after the protocol was recorded and before model inference.
They use the archived positions and require no model files. They include
two additional controls, the first five rows and uniform sampling
without replacement.

## Generate and score

We ran the 7B primary only under the [time allocation](../research-draft/resources.md).
For an optional extension repeat the loop on the 4B checkpoint.
All operations after downloading the weights
are local. Each log contains 804 requests after two toy warm-ups.
Pass `--resume` to the generator only with the same task packets,
model and log. A fresh run can produce differences in time and output.
The generator never reads the answers from the patch. It verifies
the unlabeled prompt against the preflight records for every request.

```sh
export HF_HUB_OFFLINE=1
for size in 7
do
    model="$model7"
    if [ "$size" = 4 ]; then model="$model4"; fi
    log="$work/rank-$size.jsonl"
    public="$work/ranked-$size.jsonl"
    "$py" run.py "$model" "$first" "$extra" "$log"
    "$py" verify_ranks.py "$log" --write "$public"
    "$py" - "$public" > "$work/rank-results-$size.json" <<'PY'
import json, sys
from pathlib import Path
from estimate import estimates
from verify_ranks import packet
print(json.dumps(estimates(packet(Path(sys.argv[1]))[0]), indent=2, sort_keys=True))
PY
done
```

The [numeric verification](verify_ranks.py) orders the candidate
scores, checks tie order, recovers addresses and verifies that valid
labels among the recorded twenty leading vocabulary identifiers give
a prefix of the unrestricted ranking. It retains candidate scores,
response digests and selected labels for every request. It cannot
recompute the vocabulary cutoff from the retained scores alone. Only strings containing labels
and limited punctuation pass the text filter. The raw and filtered
records must lead to identical decisions. Without the original local
logs, an excluded text string cannot be re-parsed independently.
The host must route each decision back to the same immutable source
view before any practical use. Scores never determine authorization.

## Checking model identity

Both tokenizers give identical input fingerprints on these tasks. An
unchanged prompt digest therefore cannot detect a change of weights
during a restart. Keep separate journals. Before running or resuming
a specific model, verify the files at the intended model path with
`"$py" ../research-address/checkpoint.py "$model" "$size"`.

For the published run we observed the launch command during
generation, checked every file under its model path and recorded a
digest of the complete rows written up to that point. The
[manifest](runs.json) links that partial journal to the final journal
and its 804-request published ledger. The model association is an
experiment record. The public checks verify the snapshot manifest,
generator and ledger digests. They cannot infer which model produced
the text. An independent check of the partial journal also needs the
private raw log.

```sh
python3 -B ../run_identity.py ranking
```
