# Reproduce the feedback comparison

## Offline

The [historical study](engineering.md) uses existing answer digests and
times. The [paired trials](design.md) use fresh model responses on
different problems. The [implementation](implementation.md) specifies
the distinction between verification alone and generating local edits.
The [device time allocation](../research-draft/resources.md) caps the
second model at 24 starts, preserving the original digest order.

Check the published numbers here, with assertions enabled, using
Python 3.11 or later. The verifier does not regenerate model responses,
run any published program or change a recorded outcome.

```sh
set -e
python3 -B -m unittest test_repeat test_paired test_decisions
python3 -B history.py | cmp - prior.json
python3 -B calibrate.py | cmp - calibration.json
for size in 7 4
do
    python3 -B summarize.py "$size" | cmp - "results-$size.json"
done
```

Use `python3 -B ../verify_studies.py 20` instead for a numeric
comparison with a small tolerance on floating-point means. The
[selection checker](select_replies.py) verifies the sampled task IDs
against paper 18, paired prompt identities, all requested conditions,
the margin test, reply and proposal hashes, and every local substitution
actually selected. The [reader for sealed records](audit_retry.py)
rebuilds the launch journal digest. The [counter](summarize.py)
relinks visible and reserved outcomes and recalculates the intervals.
The public files cannot independently reconstruct withheld source text,
retokenize replies or recover the complete model logits.

## New measurements

Use a **disposable copy of the full supplement** in an isolated Apple
silicon macOS environment without sensitive data. New runs execute
model-generated programs and candidate edits in the restricted workers
from papers 11, 15 and 18. Keep all protections enabled. These workers
are only for the pinned benchmark tasks. Do not offer a general service
using them.

First follow [the instructions for paper 18](../research-gate/reproduce.md).
Stop after acquiring both models and completing both first-response
journals, including budget and shadow responses. Copy the three ungraded
release files into `research-gate` as described there. No scores or
reference solutions from that study are necessary. Retain the
variables `py`, `work` and `d`, where `d` is that study's journal
directory. Work in the same disposable copy. The checks below use
an author-written addition task in both the worker test and full
journal test. They also exercise the ordinary and verification paths with toy
scores. Only the benchmark command loads a language model.

```sh
cd ../research-retry
export HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c engineering.sha256
shasum -a 256 -c live.sha256
"$py" -m unittest test_repeat test_paired test_decisions test_workers test_pipeline
r="$work/retry"
"$py" cohort.py "$d" "$r"
"$py" paired.py "$r" 7 "$work/model"
"$py" select_replies.py "$r" visible "$d" 7
"$py" paired.py "$r" 4 "$work/model2"
"$py" select_replies.py "$r" visible "$d" 4
"$py" select_replies.py "$r" seal "$r/release"
shasum -a 256 "$r"/release/*
```

`cohort.py` verifies the previous ungraded commitment and uses the
visible tests to build a separate file per model. The model receives
one problem at a time. A different first response can produce a
different cohort on a new run. In particular the 7B sample size is
determined by the number of visible failures. A complete `selected`
record can be reused after an interruption. `paired.py --resume`
checks previously completed trials in order. A marker with no completed
trial stops recovery unless `--repeat-unfinished` is also specified.
For such a restart report the extra launch and exclude its unknown
duration from completed-pair timings.

After preserving the public decisions, install the new observations in
the disposable tree. These copies replace any previously published
observations there. Only at this stage access reserved examples for
the paired retry study.

```sh
cp "$r/release/choices.json" "$r"/release/decisions-*.jsonl .
"$py" audit_retry.py "$r" "$d" "$r/graded"
cp "$r"/graded/grades-*.jsonl .
for size in 7 4
do
    "$py" summarize.py "$size" > "$r/results-$size.json"
done
```

Keep the study's private logs out of the repository. Results can vary
with numerical kernels, machine load, outputs and sandbox timing. A
reproduced calculation from the original observations and a fresh
experiment answer different questions.
