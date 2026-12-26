# Can Specification Length Guide Reasoning Effort in Coding Agents?

Working paper 32 replays 2,310 retained attempts on 165 applications in
[TestSuiteBench](https://arxiv.org/abs/2610.13065). All scripts here use the
Python standard library. We ran them with CPython 3.15.3. No API keys,
inference, paid calls, Docker, code checkout or execution of archive programs
is needed. The program reads the public data as inert JSON, CSV or text.
No transcripts, per-project outcomes, user requests, code, tool arguments
or tool output are redistributed.

## Quick checks without data

From this directory run the following.

```sh
python3 -B -m unittest -q test_effort
python3 -B verify.py
```

The 17 tests include 2,187 small optimization problems compared to an
exhaustive enumeration, direct paired bootstrap replay, duplicate tool IDs,
mixed model identities, changed usage snapshots, incomplete records,
separate sessions, token prices and the exact threshold. The aggregate
recount checks the plans and pins, verifies panel arithmetic, re-solves
the constrained comparison by its dual, and checks trace and pricing
counts against the paper. Recovering individual measurements requires
the public inputs below.

## Full replay

Set RAW to an empty or previously populated data directory **outside the
repository**. The footprint is about 4 GB. Each fetcher is offline unless
passed `--fetch`. The first three commands download only absent pinned
files from public sources. Already present files must pass all integrity
checks. A partially completed download can be resumed with the same command.
The scripts use neither credentials nor authentication. We did not identify
an explicit redistribution license on the individual trajectory cards.

```sh
RAW="$(mktemp -d)"
python3 -B source.py "$RAW/astra63" --fetch --workers 3
python3 -B specifications.py "$RAW/astra63" --fetch
python3 -B opus.py "$RAW/opus55" --fetch --workers 3
```

All remaining commands are offline. Keep RAW set to the directory above.
For the full paired replay and a separate recount, run the following.

```sh
OUT="$(mktemp -d)"
python3 -B source.py "$RAW/astra63"
python3 -B specifications.py "$RAW/astra63"
python3 -B opus.py "$RAW/opus55"
python3 -B verify.py --raw "$RAW"
python3 -B study.py "$RAW" "$OUT" --evaluation
cmp audit.json "$OUT/audit.json"
cmp results.json "$OUT/results.json"
```

Without `--evaluation`, study.py selects only the development owners.
The archived inputs must stay outside the release tree. The independent
recount uses the selected publisher rows as literal JSON objects, reads the
Astra price directly from CSV, adds final Opus token counts at their unit
rates, checks recorded message models against aggregate keys, then computes
the dual value and all leave-one-owner-out endpoints independently of
policy.py. The complete replay also checks normalized versus native tool
records. Byte comparison was tested with the interpreter version above.

## Public sources and pins

* [TestSuiteBench public index](https://huggingface.co/datasets/Kazuki1450/testsuitebench-trajectories/tree/09d8438b2d0f7905ad9cb96c301d8cc1f2825714)
  lists the releases. The four GPT-6.3 Astra revisions, uploaded December 13,
  2026, and the three Claude Opus 5.5 revisions, uploaded December 7, are
  listed in pins.json and opus-pins.json. The files also give the exact
  public timestamps. We pin the final published releases with grades and
  trajectories. Raw submissions, test suites and executables are unnecessary.
* For Astra, source.py checks six metadata files per effort by SHA-256 and
  then checks all 330 trajectory JSON files per effort against the pinned
  manifest digest. The [grading notes](https://huggingface.co/datasets/Kazuki1450/pb-traj-astra_6_3_high/blob/b3c4a246ff787975dbafefe4a853cefe7ed0744e/grading.md)
  define the retained prices and explicit mutation numerator.
* For Opus, opus.py verifies a SHA-256 over the canonical list of trajectory
  paths, lengths, Git blob IDs and large-file digests from each pinned
  Hugging Face revision. It verifies the actual contents by the corresponding
  Git blob ID or SHA-256. The [high-effort table](https://huggingface.co/datasets/Kazuki1450/pb-traj-opus_5_5_high/blob/ac40dd689f25828c6a3eee3e6cc31164e13e316d/table_summary.json)
  records the common rates we use for these attempts.
* The [publisher's results](https://testsuitebench.com/) supply the Opus
  grades and a second source for the Astra values. We extract only the
  seven named literal rows from the [published data file](https://testsuitebench.com/static/data/model-data.js?v=3)
  as text. No JavaScript is evaluated. The selected lines have SHA-256
  `69263de2ae000e8ad8c0102bbb08da64e426eeadc609f7f5724de2908d31bae9`.
  The website can change. If it revises the selected rows, the check stops
  until a matching snapshot is supplied. The public metadata-only checks
  remain reproducible from the aggregate release.
* The [official specifications](https://github.com/eth-sri/testsuitebench/tree/ad372345a04ecbbf8a371dac1cdd223aca97e238/ground_truth/spec)
  supply only their byte lengths. specifications.py checks the pinned Git
  tree and a digest of the 165 path, size and blob tuples. File contents
  are never needed.

## Plans and interpretation

The reservation, plan and usage clarification were recorded before
evaluation in revisions b6aa7be, f0a56ba and da6870e respectively.
See reservation.md, protocol.md and usage-clarification.md for prior
exposure, development choices and the audit that motivated the pricing
clarification. They were internal locks. Project owners are disjoint
between development and evaluation. Two tasks and both model families
reuse the same projects. Conditional on project and task, image names
agree within each family and differ across families. Labels in Astra
establish the model requested at launch. For Opus the strict comparison
requires confirmation in assistant and final usage records and drops
the whole three-effort panel for that task when a model tag conflicts.

The deployable function `policy.effort(specification_bytes)` returns low
through 40,960 bytes and medium above it. Its cost comparison gives each
constant strategy's means to a project-independent random mixture, which
optimizes for measured mean spend. The mixture is a retrospective comparator.
This design does not guarantee a future batch budget or a causal effect.
The recorded scores are grades of retained attempts. No early stopping or
counterfactual retry is reconstructed.

## Output guide

* audit.json aggregates per split, family, task and effort. Sparse counters
  omit zero values. A tick is USD 0.0000002. The initial message and image
  checks report counts only. In Astra, normalized calls and matching replies
  are projections of completed native command items. In Opus, native tool
  requests and results occur in separate blocks. The one Astra argument
  disagreement is retained in the count but excluded from exact matches.
* results.json contains 12 split, model, task and eligibility panels.
  `dispatch.gap` is the score minus `frontier` in percentage points.
  `weight` applies to the second named endpoint. `bill` is the standardized
  cost estimate per retained attempt. `top` uses local usage, `repeated`
  adds every snapshot, and `full_reads` removes the read discount. These
  are cost comparisons under stated historical schedules. An invoice is
  outside the archive. `stability` uses 10,000 owner draws. `capacity`
  summarizes all nontrivial upgrade counts for the Astra workload.
* For exact reproducibility the scripts preserve double-precision output.
  Values around zero can include rounding noise below 1e-10 percentage
  points. The article rounds only at presentation.
