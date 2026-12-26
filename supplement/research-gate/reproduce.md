# Reproducing the first-request experiment

## Arithmetic and routing checks

Use Python 3.11 or later, with assertions enabled. The [synthetic
client](test_flow.py) tests a crash after receipt of a completion and
before its visible grade. It records the requests across a restart,
including the feedback calls and the skipped requests filled in later.
The remaining tests exercise the [rule](router.py) in isolation and
the [request journal](online.py). They use no archived executable text,
language model, database, network or platform-specific sandbox.

```sh
set -e
python3 -B -m unittest test_router test_online test_flow
shasum -a 256 -c frozen.sha256
```

The offline estimates use the two numeric decision files, the separate
grade ledger, the recorded stage receipts and the fixed sample. The
[estimator](estimate.py) checks the model identities, sequence of
requests and skipped cases, agreement of the two sets of local decisions,
and the alignment of every proposed program with a grade. It independently
derives the optional retry queue using visible failures. Worker time,
token counts and outcomes remain measurements. File digests check their
internal consistency. They cannot certify that a program passes.

## New generation and execution

Use a **disposable copy of the supplement** and a separate, empty data
directory. The run below executes benchmark and model-written Python in
[restricted workers](../research-mechanisms/worker.py). It requires a
disposable Apple silicon macOS environment without sensitive data,
Python 3.13.15, the operating system sandbox and about 20 GB of free
space. Do not run on untrusted infrastructure or turn off any restrictions.
Use only the pinned inputs and models. Review the [execution
conditions](../research-splice/reproduce.md) and upstream terms first.

In `research-splice` follow [the setup instructions](../research-splice/reproduce.md#full-run)
through creation of `study.db` with `unpack.py`. Retain `work`, `py` and
the 7B weights. No HumanEval data, paper 15 generations or new screening
runs are needed. Move into this directory and add the second snapshot.

```sh
cd ../research-gate
"$py" ../research-address/fetch_replication.py "$work/model2"
export HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
d="$work/gate"
"$py" enroll.py "$work/study.db" "$d" --rebuild
"$py" -m unittest test_router test_online test_flow
shasum -a 256 -c frozen.sha256
```

[Enrollment](enroll.py) by recorded identifier checks the bytes of both
input files against [membership](membership.json). To repeat the original
timed eligibility screen, omit `--rebuild` and supply another empty
directory. Machine-dependent timeouts can produce different membership.
The published experiment always uses the same 384 problems.

The [implementation amendment](../research-colab/phases.md) separates
the local search, generation and visible checking into stages. We used
the same Apple silicon machine throughout. The [driver](../research-colab/local-phases.sh)
shows a fresh run with those adapters. It computes all 384 decisions
before requesting any model replies, first for the 7B reader and then,
with the same routing, for the 4B reader. It checks the whole model
snapshot and issues two toy warm-ups per launch. The file names containing
`remote` refer to the inference process, which ran locally.

Start from the disposable copy, with absolute paths for `py` and `work`.
Move aside the copy's pre-inference record to allow a new one.

```sh
(
    cd ../research-colab
    mv routing.json "$work/original-routing.json"
    sh local-phases.sh "$py" "$work"
)
```

In the measured run we preserved the routing file before continuing to
inference. There was one interruption in the 7B first stage, during
the fifteenth request. We used `generate_phase.py --resume` with
the same arguments and the first 14 complete records. A resumed generator
checks the existing prompt and response digests before making new calls.
An unfinished request has no saved response. It must be started anew.
We exclude the interrupted work from the measured durations. The
original per-task [controller](online.py) remains available for use
without grouping. Since timeouts can alter the choice, follow the staged
procedure to reconstruct this experiment.

Preserve a copy of the commitment and the two public decision ledgers
before grading. In the disposable supplement, put the three new files
next to the evaluator. Choose a fresh grade path and then install the
result for the offline counter. The copies below replace the published
observations in that disposable tree only.

```sh
cp "$d/release/choices.json" "$d"/release/decisions-*.jsonl .
"$py" ../research-colab/precommit.py
"$py" audit.py "$d" "$work/study.db" "$d/grades.jsonl"
cp "$d/grades.jsonl" .
for size in 7 4
do
    "$py" estimate.py "$size" > "$d/new-results-$size.json"
done
```

The [audit](audit.py) reconstructs the commitment from both sets of
private journals before reading any held-back checks. It evaluates each
distinct selected program per problem and repeats the reserved audit
with a longer timeout. Supplied human fixes are a calibration. They
never replace a submitted answer. New times, responses, routes and even
grades can vary. The raw logs, proposals and programs are private.
Keep them outside the research repository.
