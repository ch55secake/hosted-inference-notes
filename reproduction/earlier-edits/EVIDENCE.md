# Evidence and limits

[Earlier edits](README.md) · [Numbers](RESULTS.md) · [Full volume](../../pdf/earlier-edits.pdf)

The seven studies use different units. A position that could be removed, an opportunity to overlap two operations, and a measured reduction in the interval between requests can refer to the same work. Do not add them. A recorded model label does not independently identify the serving weights.

| Paper | Method | What can be reproduced from this directory |
| --- | --- | --- |
| [82](../../pdf/82-earlier-edits.pdf) | Earlier edits and competing clocks | The schedule calculation, membership arithmetic and aggregate tables. A portable event reader can analyse new sessions. |
| [83](../../pdf/83-enough-code.pdf) | Evidence from other passing attempts | The forecast and matching tests, aggregate checks and control tables. The complete public-source calculation also needs two Parquet files. |
| [84](../../pdf/84-first-write.pdf) | Within-issue first writes | Exact enumeration of the selection example, pairing and cost checks. Rebuilding the bootstrap and random-position results needs the source attempts. |
| [85](../../pdf/85-streamed-checks.pdf) | Three timings of the same check | The full 420-row timing analysis, stream tests and validity checks. A new timing capture needs the pinned macOS binaries. |
| [86](../../pdf/86-incremental-checks.pdf) | Reusing compiler state before the edit finishes | [Transition grid, service costs and 424 additional client records](reuse/README.md). The small [one-digit example](reuse/minimal.py) needs only Python and a trusted compiler. |
| [87](../../pdf/87-patch-previews.pdf) | Submitted artifacts and tracked versions | [Reader, secondary audit, section tests and local notice replay](preview/README.md). The public replays use the same two pinned objects as study 83. |
| [88](../../pdf/88-answer-phase.pdf) | Commentary and final replies | [Three phase rules and local delivery controls](phase/README.md). Includes projected aggregate records, 66 paired-arm runs and 20 separate checks of partial rows. |

## Engineering records

The original frame used linked OpenCode root sessions with one recorded model, GPT-6.3 Astra. It excluded forks, child sessions, mixed models and the research project. The original cutoff was 27 December 2026 at 02:39:09 UTC. A second window ends at 16:30 UTC the following day. We matched the original session fingerprints and decision, clock and token totals before analysis. Of 72 original sessions, 70 still matched. The two missing other-project sessions had 609 and 498 recorded decisions. Their earlier aggregate census included only one second consecutive native position between them. Their other missing properties cannot be recovered from that fact.

The 25 development sessions remain separate. `reserved` combines `later` (26) and `other` (19). `new` contains three later root sessions from one project. The 9,970 comparison decisions include eight without usable message clocks. No time between decisions enters the denominator. Generation sums visible and reasoning tokens under this client's accounting. No logged command was run.

* [Decision accounting](core/schedule.py) and [field measurements](outcomes/field.json) track inspection sequences, patch decisions, later tests, leave-one-project-out ranges and competing completion times.
* [Wider rules](core/broader.py) and [their counts](outcomes/broader.json) allow a longer inspection grammar or intervening actions. A lexical classification does not establish permission, relevance, successful command execution or a safe omission.
* [Patch argument timing](core/early.py) and [measurements](outcomes/input_clocks.json) compare the earliest possible start with dispatch at complete arguments. They grant a perfect choice of check while retaining its later request. The client fixture below attaches a check to the edit itself.

### Using your own records

[The portable reducer](core/observe.py) takes one ordered JSONL file per session with an opaque grouping label. Give the same label to sessions from one project. It aggregates in memory and prints counts only. It never searches for a database. The extraction, membership list, project keys and original history remain private. The portable projection matched the original decisions, wider classifications and patch clocks on all 13,774 decisions in 73 sessions and exactly reproduced all five splits in each of the three data files.

```sh
DEMO="$(mktemp -d)"
python3 -ISB example.py --jsonl > "$DEMO/session.jsonl"
python3 -ISB core/observe.py "A=$DEMO/session.jsonl"
```

The example is fictional. For real exports, keep the data local and remove unneeded fields. Preserve these fields and their ordering.

* A non-assistant record needs only `kind` and breaks adjacency. Do not silently skip boundaries.
* An assistant record has `kind` equal to `assistant`, a boolean `linked`, a `message` object and a `parts` array. The caller selects the cohort and supplies whether the active directory and project at that point match the session's linked location. Unlinked records still count, with no tracked snapshot credit.
* The message can carry `error`, `retry`, `tokens`, `time` and `snapshot`. Token fields are `input`, `output` and `reasoning`. Clocks use integer milliseconds in `created`, `firstToken`, `streamed` and `completed`. Snapshot keys `start` and `end` need only preserve nonempty equality within the session.
* A text part needs `type` equal to `text` and an indication of whether `text` is nonblank. A tool part has `type` equal to `tool`, `name`, `state` and `time`. Tool time uses `created`, `ran` and `completed`. Recognised names are `read`, `grep`, `glob`, `patch` and `shell`. Keep other tools in place.
* State uses `status`, `input` and `metadata`. Completed tools have status `completed`. The shell screen reads `input.command`, `input.background` and integer `metadata.exit`. A completed check can fail. Only distinct equality of `file` and whether `status` equals `modified` are needed for `metadata.files` on a patch. No source, tool output or patch body is needed.

For the timing check, let the unmovable end be the maximum of streaming and all fixed tool completions. Let the original critical end be the maximum over streaming and all tools. Their difference is the maximum movable tail. Advancing the selected checks by a lead before the decision can hide at most this tail and at most the critical end minus the longest selected duration plus the lead. [The clock tests](test_clock.py) compare the expression with explicit rescheduling. The residual time after the last event stays fixed.

## Longtail-SWE

The public inputs are from Nebius, [Longtail-SWE trajectories](https://huggingface.co/datasets/nebius/Longtail-SWE-trajectories/tree/dfd6075c56b7841b9c254cc70a57e39c1df0076c/data), revision `dfd6075c56b7841b9c254cc70a57e39c1df0076c`. See the [benchmark paper](https://arxiv.org/abs/2611.10304). The dataset compilation is offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These notes select two configurations, derive new labels, fit forecasts and report transformed aggregate statistics. Third-party source files, patches, prompts and answers are omitted. Keep permitted downloads private, treat the records as untrusted and follow the publisher's handling guidance.

Place both files in one local directory. [The reader](transfer/roster.py) checks all bytes before Parquet decoding.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| [swelike__claude-opus-5.5-high.parquet](https://huggingface.co/datasets/nebius/Longtail-SWE-trajectories/resolve/dfd6075c56b7841b9c254cc70a57e39c1df0076c/data/swelike__claude-opus-5.5-high.parquet) | 36,213,846 | `45b9323ae1b33c7301e60a266594202e6f6684de4386c9d50356783b113bea91` |
| [swelike__gpt-6.1-sol-high.parquet](https://huggingface.co/datasets/nebius/Longtail-SWE-trajectories/resolve/dfd6075c56b7841b9c254cc70a57e39c1df0076c/data/swelike__gpt-6.1-sol-high.parquet) | 49,548,306 | `52441cc627aa6688150be052044549b0fe6b2e1215f676a254602919f4bc2fff` |

Use a Python environment with PyArrow 22.0.0. The optional `uv` command uses its existing package cache.

```sh
python3 -IB transfer/reproduce.py /path/to/parquet
uv run --offline --no-project --with pyarrow==22.0.0 python -IB transfer/reproduce.py /path/to/parquet
```

The two commands are alternatives. [The replay](transfer/reproduce.py) recomputes [development measurements](outcomes/development.json) and [coefficients](outcomes/coefficients.json), scores the recorded fit on [comparison issues](outcomes/comparison.json) and checks the [second parser](outcomes/audit.json), [pair comparisons](outcomes/paired.json) and [selection controls](outcomes/order.json). It compares counts exactly and allows small numerical differences in floating-point coefficients. No training or evaluation executes code from the archive.

### Decisions made during analysis

1. We selected the two systems and a repository-level split before reading the trajectories. Three attempts per system and issue give 1,212 attempts. Hashing `edit-window/` followed by the repository slug and assigning first bytes below 85 to development gives 58 issues in 37 development repositories and 144 issues in 92 comparison repositories.
2. The task versions differed across systems on every development issue. We chose the same-version, release-matching screen as primary before comparison. We kept equality of the user message, a distinct trajectory, a saved passing evaluation matching the selected patch and the complete original blocks of a supported change. [Evidence matching](transfer/evidence.py) is retrospective. [Forecast features](transfer/alarms.py) see only the issue and completed actions so far.
3. The first comparison pass stopped on six Opus runs outside the event grammar. The parser, fit and decision threshold stayed fixed. We retained their 293 calls and grades in the overall workload, gave them no opportunities and excluded them from the prefix forecast. The paper reports a sensitivity crediting every one of their calls. An alternate parser and a restriction to different candidate digests support the original matching counts.
4. The [weighted logistic fit](transfer/model.py) gives equal total weight to each eligible attempt. The primary trigger uses the first qualifying inspection with a score of at least 0.50. Extra thresholds, position-only rules and perfect foresight are comparisons. A visible original block cannot prove repairability or necessity. Unassessed cases are distinct from observed misses.
5. [First-write comparisons](transfer/paired.py) followed the evidence study. The primary comparison ranks eligible runs 0 and 1, excludes tied first writes and includes failures in both cost totals. The study saw a sign reversal on another pair. [Follow-up checks](transfer/sensitivity.py) include equal task weights, a development-defined observation time and random positions. The resampling uses 4,096 draws and seeds 72301 for repositories and 5229 for random positions. The latter keeps the lower index first on a tie. The analytic example instead splits ties evenly.

## Terminal-Bench

The independent comparisons in papers 82 and 84 use [Terminal-Bench 4.1.0 submissions](https://github.com/harbor-framework/terminal-bench/tree/567c989ec147751f955f5e29f6c2d57a51f636f2/leaderboard/submissions) and their public Harbor jobs. These are existing runs. Respect the [terms](https://hub.harborframework.com/terms) and [acceptable use policy](https://hub.harborframework.com/acceptable-use) of the archive. The replay is offline and includes no downloader or individual trial files.

| Published job | Client | Retained |
| --- | --- | ---: |
| [Claude Sonnet 5.6](https://hub.harborframework.com/jobs/5559045d-9e34-59e4-b0cf-ef4825aa86b0) | Claude Code 2.1.354 | 200 |
| [Claude Opus 5.6](https://hub.harborframework.com/jobs/2415032e-4962-550f-8fb8-3ca5264efa13) | Claude Code 2.1.354 | 187 |
| [GPT-6.3 Astra](https://hub.harborframework.com/jobs/4b30c4e8-e97e-5c34-9e4f-05dfc27246f6) | Codex 0.177.1 | 200 |

An earlier subject screen kept 51 of the 66 task labels. The last 40 under the original split form this comparison. [The panel](terminal/panel.py) includes SHA-256 digests of the complete UTF-8 task names including `terminal-bench/`, the combined metadata inventory and the combined file digest inventory. Hash the task names without a newline. Only the 40 selected tasks require local details and trajectories. This yields 600 input slots before the identity screen.

```sh
python3 -ISB terminal/replay.py /path/to/jobs /path/to/details /path/to/atif
```

[The source adapter](terminal/source.py) accepts these local layouts.

* `jobs/JOB-ID.json` is the one-page public latest-attempt job response with its 330 `items`. Use the three job IDs in the links above. Alternatively pass a JSONL file with one selected job row per line, containing `id`, `task_name`, `model_name` and binary `reward`.
* `details/MODEL/ID.json` is the public detail object with the same trial id, public job visibility, matching verifier reward and `agent_execution` start and end timestamps. The reader also accepts a local projection with `id`, `grade` and `agent_execution_us`, or a single JSONL file with `id` and `agent_execution_us`.
* `atif/MODEL/ID.json` is the unchanged ATIF trajectory. `MODEL` is `claude-sonnet-5-6`, `claude-opus-5-6` or `gpt-6.3-astra` and `ID` is the lowercase public trial UUID. Do not format or re-encode these files.

[The reader](terminal/replay.py) authenticates the projected metadata, checks all file digests as one inventory, then rechecks each object before decoding. It retains a trial only when the header and every agent-step label agree with the intended system. Thirteen Opus slots fail. Trial ranks 0 through 4 are the order of SHA-256 on the lowercase UUID string before exclusion. Within-task comparisons preserve those slots. Thirty-six tasks have all 15 matching attempts. No attempt is replaced after filtering.

[The recipient totals](outcomes/external.json) count main decisions. Claude side branches are excluded. All retained Codex steps have distinct call identifiers. Main steps are adjacent only if consecutive in the record. Empty or incorrectly linked tool results fail the support requirement. [The paired totals](outcomes/transfer_pairs.json) use recorded binary rewards, main completion tokens and the agent execution phase. This is a different workload and clock from Longtail-SWE.

## Local client and compiler

For paper 85 the fixture uses a pinned OpenCode 2.6.7 binary (SHA-256 `c9590fb67689521185e5f7d640c34ac40a7bde4a4cd5bc11aefb5c73d78e2edc`) and a native macOS TypeScript 7.0.2 compiler (`2fcf9d85ba6bc78eac71afc2d008efceace6fef15d4b812c5cf625bf825935d1`). The [checker](client/checker.py) also pins the library declaration inventory. [The loopback driver](client/wire.py) verifies three older host controls in the sibling folder. Matching version names alone are insufficient for a new run. The recorded timing analysis works without either binary.

[The fixture](client/fixture.py) contains two small source inputs, configuration and an independent guide. The checker consumes only the fixed sources and compiler configuration. The guide may change separately. An [isolated hook](client/server.ts) appends a verdict after successful application. The controller validates the accepted content again when selecting a finished result. A changed contract can turn a pass into a failure or a failure into a pass. Rejected edits have no attached report. A production service would also need a coherent snapshot, input closure, explicit command authority, a resource budget and a strategy for side effects.

[The trial plan](client/plan.py) rotates all six permutations of three schedules. We first chose the ES2022-only check, then added the more expensive default libraries after measuring the compiler alone. The main gap is 500 ms with the source first. Zero and 100 ms gaps and reversed order are controls. The two checks have different requirements. Their difference is no reason to add extra work. A second series repeated the same plan after the first ran in part alongside other local analysis. Both series are included.

| File | Contents |
| --- | --- |
| [wire.jsonl](outcomes/wire.jsonl) and [replication.jsonl](outcomes/replication.jsonl) | 210 measured client runs per series, three schedules per block. Only generated fixtures are used. |
| [timing.json](outcomes/timing.json) and [repeat_timing.json](outcomes/repeat_timing.json) | Counts, within-block differences, medians and ratios of sums. The reader also checks all diagnostic, dependency, recovery, change and rejection controls. |

Timing fields use microseconds unless marked otherwise. `interval_us` spans the beginning of the scripted tool response through arrival of the next request. `process_us` includes client setup and exit. `gain` compares final arguments with the early start. `dispatch` compares after-application with final arguments. `vs_post` compares after-application with the early start. Positive differences favour the earlier action. Percentages in the JSON use parts per million. Median paired differences need not equal differences of arm medians.

The 420 client sessions produced 840 requests, 408 attached reports, 12 refusals and 428 checker jobs. Twenty completed jobs were discarded. A result may finish outside the request interval. The primary analysis measures waiting. Total resource consumption remains unknown. These sessions have no independently sampled model output or task-success measure.

## Incremental follow-up

Paper 86 reuses the client fixture with a choice of global declarations or an explicit import. It measures timing on TypeScript 7.1.2 after comparing incremental and full checks across 288 transitions on that build. The [procedure](reuse/README.md) separates the compiler issue from the scheduling experiment and documents all input packages. The [upstream invalidation change](https://github.com/microsoft/typescript-go/pull/4665) predates this study.

## Candidate and reply measurements

The [candidate replay](preview/README.md) uses the Longtail-SWE split, evaluation source and handling rules above. It matches the whole submitted patch, including file order, versions in headers, row context and final newlines. The result differs from study 83, which looked at the original side of a passing edit from a different attempt. No task, patch or command from either archive was executed.

We chose the six proposal rules on development. The first candidate is primary. The budget of two, complete output, repetition, per-path assembly and all distinct groups are comparisons on the same observations. Among 777 assessable comparison attempts, 774 have a supported decomposition. The observed-section bound assumes selection and ordering of whole sections. It allows unrestricted search, but does not cover other patch formats, reconstructing sections from source files or a host inspecting the actual working directory.

For the engineering comparison we selected a successful foreground check after a patch on development. A normal report is a nonempty text stop without tools, retry or error. Any other message boundary closes the strict stretch. Count notices on all eligible stretches, even those without a subsequent normal report. Treat changes followed by a return as changes. The three new sessions have no qualifying check notice.

### Reply labels

The response phase question followed the version study. The first-text and first-phase comparisons preceded the comparison phase counts. Scanning later parts for a final label was added after seeing nine missed reports there. We froze this new rule before looking at two additional populations through the same 16:30 UTC cutoff. We retained only GPT-6.3 Astra decisions, ranking parts in stored order. The archive cannot establish what phase was available during generation.

1. Six linked mixed-model roots in five projects provided 8,258 Astra decisions. The only false phase signal occurred on a message with a recorded error and no normal stop.
2. Thirty-three child sessions with the same project and directory as an included parent provided 714 decisions in one project. They can share tasks with the earlier groups.

Forks, later activity and the research project remain excluded. The additional message identifiers were disjoint from the 13,774 original ones. The phase-only reader reproduced all text, first-phase and scan confusion counts in the original groups. Its category-only format is specified in the [study 88 guide](phase/README.md). Private history is absent. Scanning the archived field is a retrospective classification. A useful live cue also requires timely delivery.

### Local phase trials

The loopback server uses a controlled Responses stream and a generated price change. Initial development found a fixture argument-name collision, then the wrong field name for the read control. Both were corrected before measurements. No development or smoke timings enter the measured data. The [paired exercise](phase/client.py) compares request bytes after masking two trial-specific values, the prompt cache key and temporary directory. Three blocks each contain ten paced pairs and one unpaced pair. Every paired trial keeps both the scripted message and the actual terminal stop. A label followed by a read or revised to commentary requires withdrawal.

After the paired run, we noticed that the database query selected only complete rows. The [second exercise](phase/unfinished.py) samples every text row in 20 further controlled clients. Empty rows held no phase at either sampled text boundary. The two experiments are separate. Nobody sampled a live provider or the user's active streams. The paced experiment cannot estimate production latency.

Codex assisted with research, analysis and writing.
