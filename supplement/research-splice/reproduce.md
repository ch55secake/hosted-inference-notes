# Reproducing the local repair experiments

The CPU-only [verification script](verify.py) needs Python 3.11 or later.
It consumes numeric ledgers, checks the protocol digests, recalculates
paired results and replays all timing sensitivities that keep the original
choices. A second counter implemented directly over recorded pass flags
checks the primary effects, the numbers of calls and the token totals
for the two retry policies. The tests exercise both rescued failures
and good retries prevented by a bad local choice.

```sh
python3 -B -m unittest test_policies test_edits.TestFormat test_controller test_burden test_recovery
python3 -B verify.py pilot
```

Use `verify.py` with no arguments to cover all three cohorts. This verifies stored grades and decisions arithmetically. It
does not infer their validity from their digests. Recreating every
selection and the separate language diagnostics requires the full data
and the generated source texts, which are excluded from the repository.

## Full run

Start in this folder in a working copy. This section downloads public
inputs and a local model, generates Python code, and runs candidate and
reference programs on benchmark data. Allow at least 10 GB of space.
Use an isolated, disposable Apple silicon macOS environment with
no sensitive data. The harness requires Python 3.13 and a working
operating system sandbox. The [worker](../research-mechanisms/worker.py)
uses resource limits, a restricted interpreter and a deny-by-default
profile. It is specific to the study. Never expose it as a general
execution service. Never disable its checks to force a benchmark to run.
The example below uses no remote inference.

```sh
set -e
export PYTHONDONTWRITEBYTECODE=1
work="$(mktemp -d)"
uv venv "$work/venv" --python 3.13.15
py="$work/venv/bin/python"
uv pip install --python "$py" --only-binary :all: -r ../research-address/mlx-requirements.txt
"$py" -m unittest test_policies test_edits test_example test_controller test_burden test_recovery
"$py" ../research-address/fetch_model.py "$work/model"
```

### Public programs and checks

[RunBugRun v2](https://github.com/giganticode/run_bug_run/releases/tag/v2)
assembles submissions from [IBM Project CodeNet](https://github.com/IBM/Project_CodeNet)
and cases from [multiple sources](https://github.com/giganticode/run_bug_run).
Consult each source for its terms. The supplied fixes remain out of all
prompts and decisions. [unpack.py](unpack.py) verifies both SHA-256 digests
and reads only the data for the three required tables. An archive
decompressor failed on the study machine. We used a pinned copy of the
plain dump with the same MD5 as the original archive header
(`03d20c840c644edeb4654d9f01f69a14`). An independently decompressed
identical file can be used in its place.

```sh
curl -fL --retry 3 -o "$work/runbugrun.sql.lrz" \
  https://github.com/giganticode/run_bug_run/releases/download/v2/runbugrun.sql.lrz
curl -fL --retry 3 -o "$work/runbugrun-mirror.sql" \
  https://huggingface.co/datasets/NicholasOgenstad/RunBugRun/resolve/214be9e12d601463cae59068daeda78372602355/runbugrun.sql
"$py" unpack.py "$work" runbugrun-mirror.sql
"$py" membership.py "$work" --rebuild "$work/study.db"
mkdir "$work/he"
uv run --no-project --python 3.13.15 ../research-mechanisms/prepare.py "$work/he" he
uv run --no-project --python 3.13.15 he_data.py "$work/he"
"$py" membership.py "$work" | cmp - membership.json
```

[Membership](membership.json) fixes each problem identifier and source
record, the number of lines and characters, and the digests of all six
task and grade files. Reconstructing by ID avoids machine-dependent
variation in timed screening. To repeat screening separately, run
`"$py" tasks.py "$work/study.db" "$work/dev-rescreen"` and
`"$py" tasks.py "$work/study.db" "$work/test-rescreen" --test --cap 3`.
Source execution is limited to the four visible examples at this stage.

The transfer uses [HumanEvalPack](https://huggingface.co/datasets/bigcode/humanevalpack/tree/9a41762f73a8cb23bb5811b73d5aab164efcf378/python)
and [HumanEval+ NoExtreme v0.1.10](https://github.com/evalplus/humanevalplus_release/releases/tag/v0.1.10).
[Paper 11's input builder](../research-mechanisms/prepare.py) also
retrieves the [Excision Score predictions](https://huggingface.co/datasets/WhyDoYouCare/HumanEvalFixPredictions/tree/7b3941e2196a1eaf97977e2584598db3d8f0ebb1).
[he_data.py](he_data.py) selects only the Python task, reference and test
fields for this study. No earlier model output enters generation or selection.

### Separate generation, decisions and grading

[The main search recovery](recovery.md) details the original unhandled
outer timeout and the reason for using the wrapper below.

The local [model](../research-address/model.sha256) uses the
[Qwen2.5-Coder-7B-Instruct MLX conversion](https://huggingface.co/mlx-community/Qwen2.5-Coder-7B-Instruct-4bit/tree/019cc73c45c770444708a6dd8690c66243cc5c80).
Run only one generator at a time. The experimental design is within
task. Every task keeps all format variants. The test below uses the
already fixed rules for each cohort. In the original run, pilot grading
preceded the second study question. We generated first transfer replies
before generating the main replies. All nonpilot choices, including
the feedback rounds, were fixed before the nonpilot audits.

```sh
export HF_HUB_OFFLINE=1
for part in dev he test
do
    d="$work/$part"
    "$py" generate.py "$work/model" "$d/tasks.jsonl" "$d/answers.jsonl"
    "$py" experiment.py decide "$d"
    if [ "$part" = test ]
    then
        "$py" recover_choices.py "$d"
    else
        "$py" local_run.py choose "$d"
    fi
    if [ "$part" != dev ]
    then
        "$py" retry.py prompts "$d"
        "$py" retry.py generate "$d" --model "$work/model"
        "$py" retry.py decide "$d"
    fi
done
```

[The one-second sensitivity](deadline.md) repeats both nonpilot tree
searches under the shorter outer deadline. Run separately before grading.

```sh
"$py" deadline.py "$work/test" "$work/he"
"$py" deadline_audit.py seal --folder "$work" > "$work/deadlines.json"
```

The [pre-audit record](choices.json) binds the selected program digests,
visible decisions, local survivors, call costs, prompts and reply digests
before evaluating any main or transfer answer on reserved data. Use
`"$py" seal.py --before "$work"` at this point to produce it on a new run.
The digest includes timings, which will differ in a new run.
`python3 -B seal.py | cmp - choices.json` reconstructs our record from
the released numeric ledgers after projecting out every reserved result.
This checks consistency with the private Git history. It cannot prove who
saw what data, nor establish independent registration.

Full model generations take time. The two generators accept `--resume`
after interruption with unchanged inputs. Other files are intentionally
created once. The selectors have no access to reserved I/O in their input.
The evaluation pass checks digests before running the selected programs.
Run the remaining commands in the same shell in a **copy** of this folder.
Use a fresh output directory for the generated ledgers.

```sh
mkdir "$work/reports"
for part in dev test he
do
    d="$work/$part"
    name="$part"
    if [ "$part" = dev ]
    then
        name=pilot
    fi
    out="$work/reports/$name"
    "$py" experiment.py score "$d"
    "$py" local_run.py score "$d"
    if [ "$part" != dev ]
    then
        "$py" retry.py score "$d"
    fi
    if [ "$part" != he ]
    then
        "$py" calibrate.py "$d" "$work/study.db"
    fi
    "$py" collect.py "$part" "$d" "$out.jsonl"
    "$py" details.py "$out.jsonl" "$d" > "$out-details.json"
    "$py" recheck.py "$out.jsonl" "$out-audit.jsonl" --run "$d" > "$out-audit.json"
    "$py" robustness.py "$out.jsonl" "$out-audit.jsonl" > "$out-robust.json"
    if [ "$part" != dev ]
    then
        "$py" ordering.py "$out.jsonl" > "$out-order.json"
        "$py" burden.py "$out.jsonl" > "$out-burden.json"
        "$py" test_controller.py "$out.jsonl"
    fi
    "$py" - "$part" "$out.jsonl" > "$out.json" <<'PY'
from pathlib import Path
import json, sys
import analysis
from experiment import rows
analysis.checks()
print(json.dumps(analysis.measure(sys.argv[1], rows(Path(sys.argv[2]))), indent=2))
PY
done
```

[The longer audit](recheck.py) evaluates each distinct selected program
per task in a new audit process for that task. [Rescoring](robustness.py)
preserves the original choice and charges every original request.
The measured times, selected programs and resulting grades can change
across runs. Take care to keep the original and new ledgers separate.
The [deadline audit](deadline_audit.py) defaults to the published records.
To grade a new sensitivity, copy `deadline_audit.py` and the other Python
files in this directory together with your own `deadlines.json` and both
of your nonpilot numeric ledgers to an empty directory. Run
`"$py" deadline_audit.py test --folder "$work"` and repeat for `he`.
Keep the relative link to the adjacent `research-mechanisms` directory so
that the original restricted grader can check any newly selected programs.

A digest mismatch on a model response denotes a different response,
even when both programs pass.
