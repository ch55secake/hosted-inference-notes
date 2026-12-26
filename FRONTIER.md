# Frontier coding agents

**Hosted Inference Notes · 26 December 2026**

[Read the bound volume](pdf/frontier-coding-agents.pdf) or open an
individual manuscript in [preprints](preprints/). Each LaTeX file is a
standalone article with its bibliography included. Working papers have
no external submission or review status implied.

## What to try

| Workload | Measured change | Limit |
|---|---|---|
| One known Python module | [Add up to eight locations](supplement/research-packages/README.md) before the first search. Interactions per passing repair fell 14.44% in 72 assignments. | Reply bytes rose 3.25%. Two additional passes came from one issue. |
| Claude Code with its original menu | [Compare default and Concise](supplement/research-instructions/README.md). Sonnet 5.6 made 230 tool requests against 295 on Django with 35 of 40 passes under both. | Eight issues repeated five times. Bash calls rose by two. Work inside each call is unknown. |
| Claude Code with restricted tools | [Compare configurations](supplement/research-components/README.md) on paired tasks. Stock to Max saved 48 of 138 tool requests and preserved the same 22 Django passes. | On SymPy it lost two passes. Max restricts tools including delegation and changes other settings. |
| Two clean attempts with a reliable check | [Compare orders](supplement/research-frontier/README.md). On 40 Terminal-Bench tasks, Astra before Sonnet used 25.29% fewer recorded inferences than the reverse order. | Either order succeeds if either attempt passes. Reordering cannot improve that success rate. Transfer to a different workload is uncertain. |

Count failures and bill the whole attempt. The archive studies measure
what the runners recorded. The live trials count calls to an experimental
host. Neither count can establish provider-side requests. These papers
do not recommend changing a global model setting.

## Where to start

* [30 · Retry order](preprints/30-verified-retries.pdf) includes an
  [offline CSV tool](supplement/research-frontier/README.md). It estimates
  savings from reordering two attempts and bounds the effect of their
  unknown pairing. Use only when a reliable check is available.
* [31 · Waiting](preprints/31-waiting.pdf) measures a host extension for
  processes that finish soon after the initial wait. See its
  [zero-gain control](supplement/research-poll/README.md).
* [32 · Effort](preprints/32-reasoning-effort.pdf) tests specification
  length against a randomized effort mix and a second model family.
* [33 · File writes](preprints/33-literal-writes.pdf) tests an exact
  shell rewrite and the risks of old source views.
* [34 · Retry signals](preprints/34-retry-signals.pdf) checks the actual
  utility of a recent shell failure as a trigger for a fresh attempt.
* [35 · Explicit waits](preprints/35-explicit-waits.pdf) bounds a
  possible explanation for the serial time penalty in paper 30.
* [36 · Claude Code accounting](preprints/36-cache-accounting.pdf) includes
  an [offline meter](supplement/research-usage/README.md) for recorded
  Opus 5.5 usage. A client estimate is distinct from an invoice.
* [37 · Failure reports](preprints/37-failing-paths.pdf) compares three
  reports in fresh repair trials. The [unittest adapter](supplement/research-slices/README.md)
  prints a local source excerpt for a failing example.
* [38 · Batch reads](preprints/38-batched-reads.pdf) addresses file service
  work and measures the latency penalty of serial handling.
* [39 · Changing configurations](preprints/39-switch-or-repeat.pdf) tests
  whether switching a Claude Code setting after failure beats repeating.
* [40 · Two reruns](preprints/40-two-reruns.pdf) measures how often the
  choice of a baseline run changes a configuration decision.
* [41 · Source locations](preprints/41-source-locations.pdf) tests short
  lists of names and ranges. The [local tool](supplement/research-map/README.md)
  can produce them without executing the selected file.
* [42 · Claude Code settings](preprints/42-claude-settings.pdf) isolates
  two configuration switches. The [offline tool](supplement/research-components/README.md)
  calculates paired changes in requests and grades.
* [43 · Third-party packages](preprints/43-location-transfer.pdf) tests
  the same static list on three more projects. The [replication](supplement/research-packages/README.md)
  includes the 72 sets of edits, report inputs and exact randomization tests.
  [hint.py](supplement/research-packages/hint.py) works as a single file.
* [44 · Batching instructions](preprints/44-batching-instructions.pdf) compares
  explicit grouping instructions and Claude Code's built-in Concise style.
  The [local counter](supplement/research-instructions/README.md) reads
  existing single-prompt streams.

## Evidence and overlap

| Source | Claude observations | Astra observations | Main analyses |
|---|---:|---:|---|
| Terminal-Bench 4.1.0 | 510 | 255 | 30, 31, 33–35, 38 |
| Zero2Repo | 300 | 150 | 30, 31, 34 |
| TestSuiteBench | 990 | 1,320 | 32, 36 |
| HalfToken issue pairs | 758 | 0 | 39, 42 |
| HalfToken pilot panels | 188 | 0 | 40, 44 |
| Additional HalfToken configuration records | 339 | 0 | 42, 44 |
| Additional HalfToken instruction records | 228 | 0 | 44 |
| Total archived | 3,313 | 1,725 | 5,038 records |

Each source row counts once even when a later study reuses it. Paper 42
reuses 310 of the 758 issue-pair records and adds 339 others.
Paper 44 reuses 188 records from paper 40 and 32 from paper 42.
Its 228 further records bring the HalfToken total to 1,513 sessions
labelled Sonnet or Opus 5.6. Public labels, task selection, effort,
telemetry and grading rules vary. Records from the same issue can be
dependent. These counts give coverage, with no pooled performance claim.
The archive analyses do not execute any of the recorded programs.

Papers 37, 41 and 43 add **210 fresh repair sessions on 52 distinct
issues**. Paper 37 ran 54 assignments on 18 issues. Paper 41 ran 84 on
those same 18 and 16 new ones. Paper 43 ran 72 on a further 18 issues
from three packages. The host cannot verify which model served those
assignments. Keep them separate from the labelled archives.

## Verify offline

From the directory containing this guide, run with Python 3.13 or 3.15.

```sh
python3 -B supplement/verify_frontier.py
python3 -B supplement/verify_frontier.py 30 36 --verbose
```

To repeat the behavioral checks on the reviewed edits with CPython 3.15.3,
run the following commands in a trusted disposable environment. The
default checks do not execute submitted repairs.

```sh
python3 -B supplement/research-slices/verify.py --retest
python3 -B supplement/research-map/verify.py --retest
python3 -B supplement/research-packages/verify.py --retest
```

The general verifier uses bundled observations, digests, frozen estimates
and unit tests. Running all studies also reconciles the coverage table
using the recorded trial IDs, matched slot counts and reused cohorts.
The numbered example selects two studies. No command above calls a
model or downloads data. Some studies release aggregates only. The
individual study guides distinguish arithmetic and fixture checks from regeneration
with separate pinned input archives. Full model traces are not distributed.

## Build the papers

With TeX Live, latexmk, pdfLaTeX, microtype and uv available, run

```sh
uv run build_frontier.py
uv run build_frontier.py verify
```

The build compiles the single-file sources, creates one self-contained
`.tar.gz` per manuscript in `dist/frontier-manuscripts`, then rebuilds each
in isolation. It compares the PDF bytes between builds. It checks text,
rendered pages, fonts, bookmarks and internal links in the combined PDF.
The review archive is written to `downloads/frontier-coding-agents.zip`.
The archive includes those source packages under `manuscripts/`.
The verification command checks a built archive without invoking TeX.
If PyMuPDF 1.26.5 is installed, `python3 -B build_frontier.py` also works.
Nothing is uploaded by these commands.
