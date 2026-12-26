# Experimental supplement

## Frontier coding studies

Run `python3 -B supplement/verify_frontier.py` from the repository root
to check the bundled measurements for papers 30–44. Append paper numbers
to select a subset. The [guide](../FRONTIER.md) covers data scope, the
offline archive and independent builds.

* The [trial audit](research-claude-bench/README.md) joins the three
  Terminal-Bench submissions to 765 matching trials. The
  [30 · Two-attempt comparison and offline CSV audit](research-frontier/README.md) and
  [external check](research-transfer/protocol.md) use distinct tasks.
* [31 · Waiting](research-poll/README.md) includes an optional host
  extension, its measured response counts and the zero-gain control.
* [32 · Reasoning effort](research-claude-sources/README.md) checks the
  cost comparison, usage accounting and project splits.
* [33 · Literal file writes](research-parallel/README.md) verifies the
  shell transformation on synthetic inputs, the archived counts and
  the risk of reusing old views.
* [34 · Retry signals](research-judge/README.md) checks whether late
  shell statuses contain useful evidence for spending on another try.
* [35 · Explicit waits](research-sleep/README.md) separates the timer
  contribution to the timing gap and checks the most favorable pairing.
* [36 · Claude Code cost estimates](research-usage/README.md) includes
  a standalone offline cache meter and a controlled missing-record test.
* [37 · Failure reports](research-slices/README.md) includes a Python
  adapter, the explicit action receipts, reviewed edits and a second,
  independently authored set of regression checks.
* [38 · Batch file reads](research-inline/README.md) compares single-path
  grouping, full files and batches of ranges.
* [39 · Switch or repeat](research-expansion/README.md) gives the
  matched retry comparison and the separate repository check.
* [40 · Two reruns](research-early/README.md) enumerates decision changes
  using interchangeable baseline runs and reserved tests.
* [41 · Source locations](research-map/README.md) provides the location
  generator, 84 repair sessions and a behavioral replay.
* [42 · Claude Code settings](research-components/README.md) compares
  changes in single settings and gives exact bounds for alternative
  pairings of repeated trials.
* [43 · Third-party packages](research-packages/README.md) checks
  72 new assignments on 18 issues in Click, more-itertools and packaging.
  It includes two calculations of the exact randomization test.
* [44 · Batching instructions](research-instructions/README.md) checks
  448 Claude Code records, reproduces the task figure and supplies an
  offline tool for counting requests from existing CLI events.

## Earlier studies

Run from `supplement/` with Python 3.11 or later and assertions enabled.

```sh
python3 -B verify_studies.py
```

The [verifier](verify_studies.py) runs [the first twelve studies](earlier-verification.md)
in a temporary folder and checks subsequent completed studies from their
recorded observations. Supply `01-12` or one or more later paper numbers
to narrow the checks. Source measurements and submitted candidates stay
unchanged. Optional SDK or accelerator tests can be skipped when a
dependency is unavailable. The core checks use the standard library.

Counts, ordered decisions and spellings must match exactly. For regenerated
floating-point estimates, the numerical comparison uses an absolute
tolerance of `1e-9` or a relative tolerance of `1e-11`. A digest confirms
file identity, while an interpretation of the evidence still depends on
the experiment that produced it.

## Individual commands

The following block works offline using the included measurements. The
scripts update adjacent result files, so use a copy to preserve your
starting point. None of the commands on this page sends model requests.
The paper 09 pilot guides separately describe optional hosted runs.
The original block through paper 12 reproduced byte for byte on Python
3.15.3. On Python 3.13.15 the last decimal places of some means in
`transfer/breadth.json` differed by less than 0.00000000000006.

```sh
python3 -B canopy-next/measured.py
python3 -B canopy-next/replay.py
python3 -B canopy-next/diagnose.py
python3 -B canopy-next/replay.py --old
python3 -B canopy-next/summary.py
python3 -B transfer/cover.py
python3 -B transfer/votes.py
python3 -B transfer/breadth.py
python3 -B coverage.py
python3 -B witness/frontier.py
python3 -B witness/score.py
python3 -B answers-next/bill.py
(cd research-mechanisms && python3 -B score.py)
python3 -B research-lookahead/verify.py
python3 -B research-rescue/verify.py
(cd research-toolrounds && python3 -B test_lineview.py && python3 -B audit.py)
(cd research-address && python3 -B test_codec.py && python3 -B score.py --sdk-only)
(cd research-address && python3 -B test_translate.py)
(cd research-address && python3 -B score.py | cmp - results.json)
(cd research-address && python3 -B tolerant.py | cmp - sensitivity.json)
(cd research-address && python3 -B timing.py live.jsonl | cmp - timing.json)
(cd research-address && python3 -B score.py live2.jsonl | cmp - results2.json)
(cd research-address && python3 -B tolerant.py live2.jsonl | cmp - sensitivity2.json)
(cd research-address && python3 -B timing.py live2.jsonl | cmp - timing2.json)
(cd research-splice && python3 -B verify.py && python3 -B test_controller.py test.jsonl he.jsonl)
```

These are replays and accounting checks. A recorded outcome can be
rescored, but a changed prompt, model or schedule can change that outcome.
All dollar amounts are in USD. Price assumptions are snapshots or
explicit scenarios in the papers, not invoices.

## What each paper uses

**01 · [Canopy](../pdf/01-canopy.pdf).** [Study notes and reproduction details](canopy-next/README.md).
The 1,350 published reviews are measured whole-change runs. The split
plans, costs and launches are simulations. [The six-file pilot](canopy/live.json)
records separate live work on a modified fixture. [The original cost
grid](canopy/frontier.json) predates the stronger control. The
[380-change sample](canopy/sizes.json) contains token counts and numeric
neighbour indices. The supplemental replay uses indexed seeds; the
first seed set survives as [aggregate results](canopy-next/initial.json).

**02 · [The second window](../pdf/02-second-window.pdf).** [Packing inputs](transfer/pack.json)
and [cover simulations](transfer/cover.json) describe the eight large
pull requests; the totals also charge the other 42. The `fused` group
uses compact source and diffs. [Citation study](transfer/study.json) uses
repository-relative limits. The [pilot topic labels](transfer/pilot.json)
and [usage](transfer/pilot-usage.json) describe six Astra workers on one
public change. The pilot did not use the model priced in the simulation.

**03 · [An expired prefix](../pdf/03-expired-prefix.pdf).**
[Model boundaries](transfer/ladder.json) and [refresh schedules](transfer/leases.json)
are estimates on the same historical workload. For the last four days,
compare `test.fable.3`, `test.cold.3` and `test.opus.3` in `leases.json`.
The [boundary](transfer/ladder.py) and [refresh](transfer/leases.py)
algorithms are included for inspection. Their original call-level inputs
are private. No reasoning transfer was observed or graded.

**04 · [A second trajectory](../pdf/04-second-trajectory.pdf).** Three sources:
[paired ProgramBench outcomes](relay/branches.json), [history costs](relay/prices.json)
and [review combinations](transfer/breadth.json). The 1,350 published
reviews from paper 01 are a subset of the 2,700 reviews here. Results
from a best-of-two selector use hidden verdicts retrospectively; a
test-by-test union is not an executable.

**05 · [The coverage ceiling](../pdf/05-coverage-ceiling.pdf).**
[Account for displaced spending](coverage.py) from the recorded SWDE,
ExtractBench and patch totals; [inspect the recovery scenarios](folio/traffic.json).
These are aggregate calculations, not a reconstruction of the extraction
programs. The published document outputs supplied the examples. The
historical measurements in papers 03–05 overlap; do not add their savings.

**06 · [One missing import](../pdf/06-missing-import.pdf).**
[Question-level indicators](witness/outcomes.json) cover three granularities,
five caps and five prefix shares. [Alternate representations](witness/narrow.json)
are paired by question. In [the cost grid](witness/frontier.json), `32`
means 32,768 source tokens and `1024-0.05` means 1,024 generated tokens
and a 5% miss rate. `different` means success in the original or the
stripped implementation view; `matched` repacks the original source
at their combined allowance. [Probe definitions](witness/probes.py),
[recorded responses and usage](witness/measurements.json) and
[field scores](witness/scores.json) describe four custom probes.
`score.py` treats conflicting non-null answers as unknown. These twelve
fields are neither independent trials nor benchmark answer scores.

**07 · [A passing patch](../pdf/07-passing-patch.pdf).**
[Paired repair analysis](answers-next/README.md) uses two archives from
Yang et al. Reprice [recorded API usage](answers-next/paired.json)
separately from [re-encoded graph experiments](answers-next/evidence.json).
The first uses developer-enriched candidate pools, the second supplied
edit locations. The task sets overlap and use different editing interfaces.
Neither estimates the accuracy of finding the locations in production.

**08 · [A model handoff](../pdf/08-handoff.pdf).** The
[handoff study](research-continuations/README.md) matches public
checkpoints by issue and interruption stage. [Outcomes](research-continuations/results.json),
[continuation costs](research-continuations/frontier.json) and
[whole-task budgets](research-continuations/budgets.json) use the
same recorded runs. A separate [cost sensitivity](research-continuations/increment.json)
uses the private lengths from paper 03.

**09 · [Joint context](../pdf/09-joint-context.pdf).** Compare
[citation coverage and the date-library pilot](research-exposure/report.md)
with the [12 CI configurations](research-exposure/holdout/report.md)
and the [24-case follow-up](research-interfaces/README.md).
The two CI experiments have separate frozen protocols
([first](research-exposure/holdout/protocol.json),
[follow-up](research-interfaces/protocol.json)). The
[exhaustive audit](research-interfaces/audit.json) counts all 8,640
configurations. Pilot results include scores and usage. The original
hosted answers are excluded.

**10 · [Repair controls](../pdf/10-repair-controls.pdf).**
[Analysis and methods](research-repair/README.md) and
[aggregates](research-repair/results.json) for the DeepSeek and Qwen
replays and a separate Gemini ticket-deletion experiment. The single-file
fallback uses native location records. The supplied-location graph
comparison revisits paper 07 and uses a different editing interface.
The budget experiment simulates stopping overlong answers.

**11 · [A rejected program](../pdf/11-rejected-program.pdf).**
[Pre-score design](research-mechanisms/protocol.md),
[study notes](research-mechanisms/report.md) and
[results](research-mechanisms/results.json) for HumanEvalFix and APPS.
The offline scorer reads four numeric ledgers without executing benchmark
programs. It verifies the best possible ratio when every chosen retry
counts as a call. A fresh [benchmark replay](research-mechanisms/reproduce.md)
executes downloaded programs in restricted macOS subprocesses and needs
Python 3.13. It is separate from the offline scoring step.

**12 · [Predicting tool results](../pdf/12-lookahead.pdf).**
[Aggregate timings](research-lookahead/overlap.json) cover the same
20,121 historical calls used in paper 03. [Verification](research-lookahead/verify.py)
checks the arithmetic and exhaustively tests the bound on short synthetic
chains. The [calculator](research-lookahead/README.md) accepts new durations.
The private call records remain excluded.

**13 · [Who should submit the patch?](../pdf/13-finalization.pdf).**
[Finalization replay](research-rescue/README.md) measures a fixed action
on historical single-prompt and three-prompt jobs. The
[decision rule](research-rescue/guard.py) requires an authorized,
unchanged artifact. The [offline checks](research-rescue/verify.py)
recalculate the bounds and verify both analysis manifests.
[Reconstruction](research-rescue/README.md) uses the public JetBrains
SWE-TaskFlow archive. No archived command is executed.

**14 · [Can a coding agent trust a line number?](../pdf/14-addresses.pdf).**
[Line numbering and read costs](research-toolrounds/README.md) compares
renderers, token costs and retries using the Nebius SWE-rebench archive.
[The SDK and reader study](research-address/README.md) includes a
[patch](research-address/openhands-line-addresses.patch), a reversible
[display adapter](research-address/codec.md), insertion probes on public
files and replies from two local models. [A second read](research-address/neighbors.md)
can agree across twelve lines at the wrong position. The [replication](research-address/replication.md)
uses the same files and questions. Each guide gives pinned inputs and
explains the scope of the measurements.

**15 · [Where should a coding agent search after a failed repair?](../pdf/15-repair-search.pdf).**
[Decisions and measurements](research-splice/README.md) for 412 natural
submissions and 164 injected bugs. The [plan](research-splice/protocol.md)
compares placement, local edits and feedback. [Decision digests](research-splice/choices.json)
cover the two nonpilot cohorts before reserved scoring. The
[offline verifier](research-splice/verify.py) reconstructs costs and paired
intervals. See [the controller](research-splice/controller.md) for usage
and [reproduction](research-splice/reproduce.md) for the separate macOS runs.

**16 · [How many tokens does a row address need?](../pdf/16-row-labels.pdf).**
The [archive replay](research-handles/archive/README.md) prices four
label systems and a per-view explanation. The [live experiment](research-handles/README.md)
compares 1,152 fresh selections on 144 SWE-rebench issues. The
[model manifest](research-handles/runs.json) covers both readers.
[Reproduction](research-handles/reproduce.md) includes a second
calculation of the [exploratory fallback](research-handles/recovery.md).

## Optional reconstruction from upstream data

The commands below need the network. Use a new directory outside the
checkout for `DATA`. The downloaded source archives and generated prompt
packets stay there. The paper 06 probe generator only assembles input
material.

```sh
DATA="$(mktemp -d)"
uv run --no-project canopy-next/harvest.py
uv run --no-project transfer/pack.py
uv run --no-project transfer/study.py
python3 -B transfer/votes.py --download
uv run --no-project witness/windows.py "$DATA/repos"
uv run --no-project witness/narrow.py "$DATA/repos"
uv run --no-project --with tiktoken==0.14.0 witness/probes.py "$DATA/repos" "$DATA/packets"
python3 -B answers-next/paired.py
uv run --no-project answers-next/evidence.py
uv run --no-project --python 3.13 research-continuations/extract.py "$DATA/debt"
uv run --no-project --python 3.13 research-continuations/analyse.py "$DATA/debt"
uv run --no-project --python 3.13 research-continuations/frontier.py "$DATA/debt"
uv run --no-project --python 3.13 research-continuations/budgets.py "$DATA/debt"
uv run --no-project --python 3.13 research-exposure/study.py
uv run --no-project --python 3.13 research-repair/replay.py > "$DATA/repair.json"
cmp "$DATA/repair.json" research-repair/results.json
```

Run the offline block again to refresh dependent tables. The scripts
read public records and source text; they do not run downloaded model
outputs. The ProgramBench reconstruction has a separate [input guide](relay/README.md).

To reproduce the deterministic CI checks, use the same temporary
directory. These commands run the integrity-checked npm package via
Node.js. They require no model account.

```sh
mkdir "$DATA/ci"
uv run --no-project --python 3.13 research-exposure/holdout/experiment.py prepare "$DATA/ci"
uv run --no-project --python 3.13 research-exposure/holdout/ambiguity.py "$DATA/ci"
uv run --no-project --python 3.13 research-interfaces/probes.py audit "$DATA/ci"
```

Only the hosted runs in the [date pilot](research-exposure/README.md),
[CI pilot](research-exposure/holdout/report.md) and
[follow-up](research-interfaces/README.md) require a configured OpenCode
account. Their `live` and `resume` commands may incur charges.

## Provenance

- [IronBee notice](canopy-next/NOTICE) · [Martian and Scaling Proactive Compute notices](transfer/NOTICE).
  The latter also covers the SWE-QA-Pro location work in `witness/` and
  `research-exposure/`.
- [ProgramBench analysis and attribution](relay/README.md) · [Beyond Localization notice](answers-next/NOTICE).
- Paper 05 links to the original [SWDE split](https://huggingface.co/datasets/Vikrantkhedkar/swde-extraction),
  [ExtractBench](https://huggingface.co/datasets/llamaindex/ExtractBench-results)
  and [Pro](https://huggingface.co/datasets/llamaindex/ExtractBenchPro-results) results.
- [Handoff Debt notices](https://huggingface.co/datasets/kc-academy/handoff-debt/blob/79244eedc9d58349da0fcf1a2e05916e0ac5af00/THIRD_PARTY_NOTICES.md),
  [Beyond Localization](https://github.com/buaabarty/beyond-localization/tree/1d2eba147b25d167110114b775c2c85e04eebf43) and the
  [program archives](research-mechanisms/reproduce.md) provide records
  for papers 08, 10 and 11.
- Paper 10 also aggregates issue-level outcomes from Joshua Heisler and
  Andreas Fischer’s [replication package for *Self-retrieval on SWE-bench
  Lite*](https://doi.org/10.5281/zenodo.23133980), v1.0.0,
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  The analysis pairs runs by issue and compares alternative rules for
  selecting evidence. The original runs are excluded.

Original datasets and repositories retain their respective terms.
