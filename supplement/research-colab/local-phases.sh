#!/bin/sh
# Recreate the three stages in a disposable copy with paper 18's evaluator.
# Run from research-colab after enrollment. The work directory is absolute.
set -eu
py=$1
work=$2
d="$work/gate"
test -x "$py"
test -f "$d/tasks.jsonl"
test ! -e "$d/held.jsonl"
test ! -e routing.json
export HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c phases.sha256
"$py" -B route_phase.py "$d" route
"$py" -B precommit.py --new "$d"
for size in 7 4
do
    model="$work/model"
    if [ "$size" = 4 ]; then model="$work/model2"; fi
    folder="$d/$size"
    for phase in first budget shadow
    do
        "$py" -B route_phase.py "$d" prepare --size "$size" --phase "$phase" --model "$model"
        requests="$folder/$phase-requests.jsonl"
        digest=$(shasum -a 256 "$requests" | cut -d' ' -f1)
        engine="$folder/$phase-engine"
        "$py" -B generate_phase.py "$requests" "$digest" "$model" "$size" "$engine"
        cp "$engine/receipt.json" "$folder/$phase-remote.json"
        cp "$engine/calls.jsonl" "$folder/$phase-calls.jsonl"
        "$py" -B route_phase.py "$d" close --size "$size" --phase "$phase" --model "$model"
    done
done
"$py" -B ../research-gate/commitments.py "$d" "$d/release"
shasum -a 256 "$d"/release/*
