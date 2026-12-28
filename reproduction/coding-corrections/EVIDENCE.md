# Evidence and limits

[Coding corrections](README.md) · [Measured results](RESULTS.md) · [Offline explorer](explore.html) · [Papers 89–99](../../pdf/coding-corrections.pdf)

These studies use three kinds of evidence. A recorded model name identifies the label in a source. The experiments made no new requests to a hosted model.

| Evidence | Units | What can be independently checked here |
| --- | --- | --- |
| Existing public trajectories | Issues, attempts and recorded calls | Signed differences, selection example and workload checks. An optional comparison against pinned local source files regenerates five aggregate files. |
| Linked engineering sessions | Decisions, tool results, version changes, notices and reports | Reconciliation of aggregate counters and independent algorithms on supplied events. Private observations cannot be recreated from the totals. |
| Scripted client trials | 561 isolated client runs | Full projected records of the constructed cases, expected outcomes, order and arithmetic. Fresh runs need a compatible macOS host and the pinned client. |

## 89 and 93 · Existing trajectories

**Longtail-SWE.** The public source is Nebius, [Longtail-SWE trajectories at revision dfd6075c](https://huggingface.co/datasets/nebius/Longtail-SWE-trajectories/tree/dfd6075c56b7841b9c254cc70a57e39c1df0076c/data). The compilation is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We selected the Claude Opus 5.5 high and GPT-6.1 Sol high files and computed new command categories, labels and aggregate comparisons. [Source names, sizes and digests](../earlier-edits/EVIDENCE.md#longtail-swe) and the [reader](../earlier-edits/transfer/roster.py) are shared with the preceding volume. Keep permitted copies in one directory, unmodified. The supplement omits the prompts, completions, patches and third-party code.

The same repository split gives 58 development and 144 comparison issues. There are three recorded attempts per system and issue. In the comparison, six Opus attempts containing 293 calls are outside the action grammar. The signed comparison uses eligible pairs for the same issue and task version with distinct first apparent write positions. Runs 0 and 1 are primary. The other two pairs share attempts. We did not run either model. Agreement with a saved grade concerns the submitted artifact.

[split.py](public/split.py) assigns mutually exclusive action families and [signals.py](public/signals.py) tests for checks and printed summaries separately. A command can contain a mutation and a check. The second time origin in [landmark.py](public/landmark.py) counts nonterminal positions strictly after the first recognised adverse result from the first write onward. An unmarked attempt contributes zero to that tail. Conditioning on the presence of a mark can select longer runs. The supplement computes the corresponding conditional randomisation example and checks it against direct enumeration in [test_pairs.py](tests/test_pairs.py). It does not randomise when an agent should edit.

**Terminal-Bench.** The independent command comparison uses [Terminal-Bench 4.1.0 submissions](https://github.com/harbor-framework/terminal-bench/tree/567c989ec147751f955f5e29f6c2d57a51f636f2/leaderboard/submissions) and the existing Harbor jobs for [Claude Sonnet 5.6](https://hub.harborframework.com/jobs/5559045d-9e34-59e4-b0cf-ef4825aa86b0), [Claude Opus 5.6](https://hub.harborframework.com/jobs/2415032e-4962-550f-8fb8-3ca5264efa13) and [GPT-6.3 Astra](https://hub.harborframework.com/jobs/4b30c4e8-e97e-5c34-9e4f-05dfc27246f6). Respect the [terms](https://hub.harborframework.com/terms) and [acceptable use policy](https://hub.harborframework.com/acceptable-use). The 40-task [selection and inventory](../earlier-edits/terminal/panel.py) has 600 original slots. Thirteen Opus attempts fail the identity check. The three retained counts are 200, 187 and 200 respectively.

Supply public job listings under `jobs/JOB-ID.json`, the corresponding detail objects under `details/MODEL/ID.json` and unmodified trajectory bytes under `atif/MODEL/ID.json`. Use `claude-sonnet-5-6`, `claude-opus-5-6` or `gpt-6.3-astra` and the lowercase trial identifier. The [source adapter](../earlier-edits/terminal/source.py) describes the projected alternatives and [replay](../earlier-edits/terminal/replay.py) authenticates the inventory.

With Python and PyArrow 22.0.0 locally available, run either input independently or supply both options together. This optional replay reads only local copies. It has no downloader and never executes an archived command.

```sh
python3 -IB reproduce.py --longtail /path/to/parquet
python3 -IB reproduce.py --terminal /path/to/jobs /path/to/details /path/to/atif
```

[reproduce.py](reproduce.py) requires exact agreement for [development](results/long-dev.json), [comparison](results/long-test.json), [selection](results/landmark.json), [Longtail diagnostics](results/diagnostics.json) and [Terminal-Bench diagnostics](results/terminal.json). The [status screen](checks/signs.py) distinguishes a whole command, the candidate producer and their union. A printed failure summary can be historical, quoted or intentionally handled. A missing diagnostic can reflect clipping or a different result field.

## 90–97 and 99 · Engineering sessions

The previous census ended on 27 December 2026 at 02:39:09 UTC. Eligible roots were linked to an engineering project, used the recorded GPT-6.3 Astra model throughout and excluded children, forks and research sessions. We matched the previous panel, membership fingerprint and ordinal, decision count, timing and usage. The 25 development roots matched. Four of 26 later roots and two of 21 other-project roots did not. The comparison is conditional on the remaining 41 roots across 13 projects. Missing membership has no inferred cause. [Paper 90](../../pdf/90-correction-loops.pdf) and [the bounds in the numerical tables](RESULTS.md) give the consequences of allocating none or all of the missing mass to the exact windows.

Separate comparisons through 28 December at 18:18 UTC include six mixed roots and three newer single-model roots. Every other model breaks a mixed stretch. Only target-model decisions count. The panels were reused for different questions. Their observations are neither independent replicates nor a random sample of coding tasks.

### Replaying a fictional session

The following commands use [a seven-decision example](example_session.py). The temporary directory is for invented data only. One failure is delivered after a read. Requiring unbroken assistant adjacency loses the window. Accepting its linked notice recovers one.

```sh
d=$(mktemp -d)
python3 -ISB example_session.py > "$d/events.jsonl"
python3 -ISB flow/cycles.py "demo=$d/events.jsonl"
python3 -ISB flow/cycles.py --notices "demo=$d/events.jsonl"
python3 -ISB flow/versions.py "demo=$d/events.jsonl"
python3 -ISB flow/progress.py --notices "demo=$d/events.jsonl"
python3 -ISB flow/audit.py "/demo=$d/events.jsonl"
python3 -ISB checks/field.py "demo=$d/events.jsonl"
python3 -ISB editions/exposure.py "demo=$d/events.jsonl"
python3 -ISB stream/clock.py "demo=$d/events.jsonl"
python3 -ISB answers/lead.py "$d/events.jsonl"
python3 -ISB answers/prepare.py "$d/events.jsonl"
printf '[[0,"Wake"],[1500,"Sleep"],[1700,"DarkWake"],[1900,"Wake"],[9000,"Sleep"]]\n' > "$d/power.json"
python3 -ISB stream/power.py "$d/power.json" "demo=$d/events.jsonl"
python3 -ISB stream/restarts.py "$d/power.json" "demo=$d/events.jsonl"
printf '[[1500,200]]\n' > "$d/durations.json"
python3 -ISB stream/repeat.py "$d/power.json" "$d/durations.json" "demo=$d/events.jsonl"
```

For a separate local evaluation prepare one ordered JSONL file per session. Keep any real inputs, intermediate results and identifiers private. The reducers take `GROUP=FILE` arguments except for the answer scripts, which take file paths, and `flow/audit.py`, which takes `LINKED_DIRECTORY=FILE`. Group labels must be consistent within a project. The directory is used for lexical comparison. No file mentioned in an event is opened. [The reader](flow/reader.py) and [preceding grammar](../earlier-edits/core/observe.py) define the projection.

* Each assistant event has `kind` equal to `assistant`, a Boolean `linked`, a `message` object and ordered `parts`. Set `linked` only for the correct project and directory. Optional `snapshot.start` and `snapshot.end` in the message are opaque nonempty state identifiers. An absent identity gives no evidence of equality.
* Message times `created`, `firstToken`, `streamed` and `completed` use a common millisecond clock. Include `finish`, `tokens`, `error` and `retry` as recorded. The message clock is usable when positive and ordered. Tool clocks belong in each part’s `time`. A text part can carry `native.phase` and the pair `stored` of row creation and update times for paper 94.
* Tool parts carry `name` and `state`. Include the original status, input, text content and metadata. A completed foreground shell result needs an integer exit. A pending launch has a nonempty `shellID` with running status. A notice has `kind` equal to `notice` and metadata with source `shell`, the same identifier, completed state and integer exit. Other boundaries can be represented by a single `{"kind":"gap"}`. Keep boundaries at user input, missing events, other systems and uncertain associations.
* A successful single native patch in a clean decision counts as an edit. The independent diff audit uses the file, status and unified patch text in the tool’s metadata. Use consistent identities and relative timing. Redacting content or converting paths changes what can be matched. The local database adapter and the original records are deliberately absent.

### How the labels were selected

**Correction windows.** The first screen was strict foreground adjacency. Accepting linked shell notices was a specified sensitivity that recovered many more checks. Both appear in [cycles](results/cycles.json). The exact screen compares the complete canonical input. A separate screen compares command and directory. The failure result must be observable before the next qualifying edit. The first launch of the closing success is excluded from the charge. [The second matcher](flow/versions.py) reconstructs closed windows from the passing side and compares their unions with [the opening-side calculation](flow/cycles.py). [Version checks](results/versions.json) distinguish a constant tracked state from agreement with the inputs of a real check.

**Repeated work.** [progress.py](flow/progress.py) uses the first departure from a version to recover the union of return intervals and tests exact repetitions of displayed text. [audit.py](flow/audit.py) separately counts successful patches with equal endpoints and later additions seen in a numbered read or the old side of another patch. A matching line need not have been written by that action. See [the broad groups](results/progress.json) and [the event audit](results/incidents.json).

**Sleep.** Inspection of empty and failed decisions motivated the [deadline sweep](results/stalls.json). A separate [power comparison](results/sleep.json) followed the large raw leads. A preliminary parser admitted wake-request lines and was discarded. Retained data use only actual Sleep, DarkWake and Wake transitions from the local power log. See the [pmset manual](https://github.com/apple-oss-distributions/PowerManagement/blob/main/pmset/pmset.1). The optional transition file is an ordered JSON array of millisecond and label pairs on the same clock. No collection of machine history occurs in these programs. The [power reducer](stream/power.py) unions complete exclusions, distinguishes the first return from a full wake and varies each endpoint by two seconds. The [restart comparison](results/restarts.json) publishes the counts for the affected groups and two total counters. It includes ordinary work that would also be delayed by a deferral rule. No process, device or power setting was changed by the replay.

**Repeat extraction.** The host history changed during verification. We keep the first aggregates and [an additional comparison](results/confirmation.json) on the same 41 sessions. A separate read reproduced the additional comparison exactly. [repeat.py](stream/repeat.py) takes a second JSON array of sleep entry times and explicit durations in milliseconds. It credits only unambiguous positive durations equal to the time until the first return. It intersects those spans directly with each covered alarm interval and repeats after removing two seconds from each end. The longest adjusted interval in the latter calculation is 69.734 seconds. Starts classed as background wakes changed from 171 to 164. We cannot reconstruct which transitions changed or why.

**Status.** The field comparison in [field.json](results/field.json) requires completed foreground results. It uses the same two command screens as the public-archive analysis. A possible mention of a filter, a syntactically simple pipeline and a demonstrated masking error are three different forms of evidence. None of the five simple head or tail cases in this field comparison had the adverse-with-success signal.

**Review.** [The historical lead calculation](results/answer.json) uses stored rows, which cannot establish visibility at a live subscriber. The [stricter version calculation](results/prepare.json) invalidates an open version at a failed decision, a gap or a new change. A pending row prompted the timed alternative after a separate visibility experiment. The 250 ms rule is an example. The 500 ms variant retained the same 83 preparations with two fewer starts and less total overlap at the displayed settings. A live system must choose a tradeoff for the cost and duration of its own work.

**Attribution.** Five of the 13 closing launches in paper 90 had an edit before their result. We then examined [all matched asynchronous checks](results/exposure.json). The warning in [pending.py](editions/pending.py) is checked against explicit position searches in [exposure.py](editions/exposure.py). A later qualifying success can be unrelated to the original check. The historical data have no complete read set or process finish clock for these jobs. We did not classify final statements as correct or incorrect.

### Build clocks and repeat evidence

Paper 96 retains the earlier text-stop boundary. [ledger.py](returns/ledger.py) expects the same event projection with an absolute working directory `wd` on each assistant event and the returned shell text `body` on each notice. Each separate build row supplies a positive integer `id`, argument array `argv`, root directory `root`, integer `started_ns` and `total_ns` and an integer `exit_code` or null. Optional fields include the process ID, phase durations in nanoseconds and equality labels for builder, revision and workspace. Command text remains inert. The private projection was read-only. The public sample invents every value.

```sh
d=$(mktemp -d)
python3 -ISB returns/demonstrate.py
python3 -ISB returns/demonstrate.py events > "$d/events.jsonl"
python3 -ISB returns/demonstrate.py builds > "$d/builds.jsonl"
python3 -ISB returns/timing.py "$d/builds.jsonl" "demo=$d/events.jsonl"
python3 -ISB returns/timing.py --analysis evidence "$d/builds.jsonl" "demo=$d/events.jsonl"
python3 -ISB returns/timing.py --analysis extra "$d/builds.jsonl" "demo=$d/events.jsonl"
python3 -ISB returns/resume.py "demo=$d/events.jsonl"
```

Require one match by time and arguments before looking at directory, exit or history references. The primary interval extends from one millisecond before tool dispatch to 500 ms after. [The build counts](results/builds.json) retain 100, 200 and 2,000 ms alternatives and two 30-second displacements. A job number in text corroborates the match. It grants no authority to access another job. The candidate must agree on directory and integer status and have a feasible end. Reject ambiguous candidates, reused builds and conflicting references. Confirmation requires a matching reference. Keys absent from an aggregate count as zero. Publication excludes per-job records, the lookups and any historical command text.

[The timing reducer](returns/timing.py) compares start plus total duration with each patch and decision clock using 0, 100, 1,000 and 2,000 ms margins. The clock sources can diverge during suspension. The first recorded assistant time can precede visibility to a subscriber or transmission of the request. The observed gap does not measure recoverable time. [The contrast reducer](returns/contrasts.py) compares later attempts with the same complete task input and separately with the same command and supplied directory. The [two exact repeats](results/contrasts.json) and the stricter diagnostic checks arose from exploratory analysis. The one disagreement was selected by outcome. Its source-line test requires a valid diff, a trimmed added line of at least 12 characters absent among removals and absent in the first display, and a whole-row match after an optional line marker. The same-line and six-line neighbourhood tests preserve only counts.

### When the caller stops

[The extended reducer](returns/resume.py) crosses a clean report but never a user message or other original break. [The report totals](results/reports.json) count all pending shells separately from the narrower checks. Follow-up decisions run through the next report or break. [The extended build totals](results/extended.json) recover the original notice count and separately report the checks spanning a report. The archive contains no retained live queue stream for these sessions, so the API observation below uses new fixtures only.

[The standalone reader](returns/finalize.py) expects ordered JSON records from one OpenCode command. Feed every parsed record, preserve the text as it arrives and invalidate the reader on any missing or malformed data. Call `close` only after draining the output and collecting the real exit code. Unexpected event types or session changes cause abstention. The pilot exposed an explicit wait after a stopped step. The revised reader withdraws its provisional marker while the command waits.

[The server observer](returns/inbox.py) expects structured host events. A tool name at input start and a successful launch identify a shell. A synthetic result carries the same shell ID and an inbox ID. The observer records delivery only when that inbox item is delivered. A status of `launched` means that no matched completed entry has been seen yet. It cannot establish that the underlying process is still running. Reset on disconnection. Repeated job or inbox IDs make the association uncertain. A delivery can report a failing test. The separate edit flag requires an edit called after enqueue and completed before delivery. The memo control shows why this cannot establish that a test has become invalid.

The controlled task declares a single required test. [The direct API comparison](returns/direct_trial.py) observes whether the first execution success already includes the delivered result, then compares against selecting the first success after that delivery. In the pending condition the test is released only after the first execution success or a bounded timeout. All 12 reached success first. The subsequent execution and follow-up request were observed without submitting another prompt. This intervention distinguishes one execution from a whole task. It does not estimate a natural timing distribution.

### Foreground checks and outstanding jobs

[The wait analysis](returns/cohort_wait.py) uses the same assistant and shell projections. At a user message or the other original breaks it clears outstanding jobs. It retains the history across a clean stop for the purpose of counting later completion notices. Run it on the fictional data in the preceding example with the command below.

```sh
python3 -ISB returns/cohort_wait.py "demo=$d/events.jsonl"
```

[The aggregate counts](results/concurrency.json) cover only the original 25 development and 41 comparison sessions. We used the same narrow check recogniser as in the earlier return study. A foreground exit requires an integer status with no true background flag. A running return needs a shell identifier and running status. The analysis records the absence of the background field separately from explicit false. An interval extends from the recorded tool start to tool completion. Positive overlap means a strict intersection of two such intervals, which can include client overhead. Several simultaneous starts may share a decision. Check-only adjacency requires two consecutive valid assistant decisions with one foreground check each and no intervening event. The wider measure allows other tools and checks in each decision. Neither establishes independence or the permission to combine tests.

For an omitted background flag, compare elapsed tool time against the timeout supplied by the agent or 120,000 ms when omitted. Count absolute differences up to 1,000 ms. This descriptive test does not assign a mechanism to a historical transition. The pinned client's timeout description motivated the default. The archives can include other clients. No correction for machine sleep was applied to this comparison. A synthetic completion must match the recorded identifier and carry an integer exit before a break. A missing completion within this stretch cannot establish that the caller dropped it.

[Required](returns/required.py) is a small observer for known required calls in a trusted stream. A host binds each slot to exactly one successful shell tool response, including a response that only acknowledges a pending job. Pass *structured* metadata to `record`, followed by the corresponding delivered events from [Order](returns/inbox.py) to `deliver`. A completed failure is as informative as a pass. The observer withholds the set of exits on partial evidence. The job identity must be unique in the session. Invalidate both observers on discontinuity, loss of identity or contradictory events. Reject an incomplete state at a caller deadline. No change to a command, timeout or client lifecycle is made. A host still has to check whether the reply conveys both results and whether the right versions were checked. The aggregate analysis cannot replay this protocol from the historical records.

## Optional client runs

The following drivers start a specific macOS OpenCode 2.6.7 executable on `PATH`. The expected SHA-256 is `c9590fb67689521185e5f7d640c34ac40a7bde4a4cd5bc11aefb5c73d78e2edc`. The drivers depend on the [host controls](../agent-actions/host/), including `sandbox-exec`, the loopback policy, a temporary project and an isolated profile. The Python checks use `/opt/homebrew/bin/python3`. Keep the sibling directories intact. The drivers abort on missing controls. Use the archived records on other systems. Run from this directory with assertions enabled and a compatible local setup.

```sh
python3 -ISB checks/client.py smoke
python3 -ISB checks/framework.py smoke
python3 -ISB checks/filtered.py smoke
python3 -ISB answers/barrier.py smoke
python3 -ISB answers/live.py smoke
python3 -ISB editions/client.py smoke
python3 -ISB returns/client_trial.py smoke
python3 -ISB returns/server_trial.py smoke
python3 -ISB returns/pending_run.py smoke
python3 -ISB returns/direct_trial.py smoke
python3 -ISB returns/host_trial.py smoke
python3 -ISB returns/pair_trial.py smoke
```

The last two drivers also require Caelum CLI 0.1.380 with digest `d4abe6656c9290cd4871c39e0f186305f1c6c93c093df50fc0093489b8a4b99b` on `PATH`. The server drivers use a fresh loopback service and a one-use password. They never attach to an existing server. The Caelum comparison starts the terminal command with the OpenCode provider and an invented prompt. It preserves automatic naming. None of the drivers requires a provider key. On incompatible hosts the recorded results and offline tests remain usable.

For the two-test driver, replace `smoke` with `short` and then `long` for the full schedules. The four long controls take about eight minutes together. For the other drivers, omit `smoke` for the measured designs and redirect each JSONL capture to a separate file outside the supplement. Do not overwrite the archived results. New timings, byte counts and process behaviour can vary. The receiver scripts the next tool calls and normal stop. All fixtures are invented. The host commands supplied to the client are fixed by the drivers. Real engineering sessions are never replayed into the client.

| Trial records | Runs | Controls |
| --- | ---: | --- |
| [Generated diagnostics](results/checks.jsonl) | 96 | Three known outcomes, two lengths, head and tail, four methods, then reverse order. The long view omits the verdict. An import-path pilot was corrected before measurement. |
| [Python unittest](results/framework.jsonl) | 72 | Two outcomes, 32 or 4,096 tests, full result once per suite or four methods on either side, then reverse order. Completion is witnessed separately from the displayed exit. |
| [Filtered unittest](results/filtered.jsonl) | 48 | Two outcomes, three literal searches, four methods in both orders. The pilot established the client’s empty-output presentation. A no-match search is allowed. |
| [Visibility barriers](results/barrier.jsonl) | 20 | Two blocks of ten response schedules. Read the temporary profile before and after each scripted event. The earlier timestamp can precede a visible label. |
| [Live review](results/live.jsonl) | 36 | Three blocks of six pairs with and without a private diff observer. Compare the prepared diff with the end state and retain withdrawals and negative leads. |
| [Background results](results/editions.jsonl) | 45 | Fifteen schedules in original, reverse and rotated order. Capture the actual reads, verify the original request bytes and compare attribution rules on every row. |
| [Standalone stops](results/stops.jsonl) | 42 | Three blocks of 14 runs. Hold the reply or send initial text. Use a read, a price edit, a report and a no-job control. |
| [Managed servers](results/server.jsonl) | 66 | Repeat those 42 schedules and add 12 unrelated edits and 12 tests allowed to read only after the edit. |
| [Delayed attached jobs](results/pending.jsonl) | 12 | The gate can open after command exit or on a bounded delay. All 12 commands remained open until the delay elapsed. |
| [Direct prompts](results/direct.jsonl) | 24 | One prompt per server, no CLI consumer. Vary two verdicts, two response modes, two release orders and three delays. |
| [Terminal caller](results/host.jsonl) | 48 | Two blocks, two verdicts, three delays and four conditions. Compare the foreground, earlier and later background results in Caelum and a later result in native OpenCode. |
| [Paired tests](results/pairs.jsonl) | 52 | Six short conditions on both test orders and both failure locations in two blocks, then four long controls. |

The first three series use the producer’s exit and completion as ground truth. [Bash pipeline status](https://man7.org/linux/man-pages/man1/bash.1.html) and [grep exit status](https://www.man7.org/linux/man-pages/man1/grep.1.html) explain why a filter can change the interpretation. [The display tests](tests/test_display.py) also exercise the bounded reader across byte and line boundaries.

The two-file series extends a pilot with a split read where a different intermediate version also passed. We retained it and added the stronger case in which every complete state fails before running the three blocks. [The schedule table](editions/plan.py) specifies the order independently of [the isolated driver](editions/client.py). The receipt is trusted only within this controlled checker. A job writing its own claims into a working directory would supply insufficient evidence in a real project. Relevant precedents include [atomic snapshots](https://doi.org/10.1145/153724.153741) and [Bazel’s discussion of changing build inputs](https://bazel.build/versions/7.3.0/remote/caching?hl=en).

[The terminal experiment](returns/host_trial.py) makes a real Python child exit with the test outcome. The receiver reads an explicit status marker from the tool return before reporting the verdict. It never predicts the answer from the opening read. The signal `submitted` represents an acknowledgement with a stop reason. The runner announces readiness before waiting for the gate. In the early condition the delay holds the reply after test completion. In the other three arms it holds the test after readiness. Signed time is command exit observed after draining output minus gate release, in microseconds. The driver records the presence of the child return at exit and a second time one second after joining the gate thread. Missing results by this deadline remain unresolved. The comparison covers the installed terminal CLI only. It cannot establish a desktop defect or identify the exact process shutdown path.

[The two-test driver](returns/pair_trial.py) requests a plan read, two independent Python tests and one report. One test passes and the other fails. Each runner records a start, waits its assigned time, runs a real unittest as a child, records an exit and end, then prints a distinct marker. The scripted receiver reads markers only from tool results or synthetic user notices and validates them against those exit records. The first tool response can be a running receipt. The command is scored on printing the two correct verdicts together. An acknowledgement alone fails. At client return the driver reads any available markers. It records missing starts or ends as unknown. This protocol does not establish whether any unobserved child later ran.

The first pilot assumed that a background runner would have started by the time the terminal returned. An absent marker invalidated that assumption. In a second pilot we recorded missing markers and checked both stored tool outcomes directly. Neither pilot contributes to the 52 measured runs. For the short series, the unit hold is 250 ms and the pack hold is 1,200 ms. The order of the two requested tests and the location of the failure vary independently. Each of six conditions appears in the four cells, then the complete order is reversed. For the 124 s pack hold, the two cells swap order and failure together, and reverse the order of default and longer waits. Those controls are separate from the short comparison. All holds precede the real child test. Keep the elapsed time of an incomplete answer separate from the time to receive a valid pair.

[The pair scorer](returns/score_pairs.py) checks the schedules, coverage per request, observed exits, intervals and correspondence with the other archive tables. Times are microseconds from command launch. Each runner interval is censored at command return when no end is observed. The overlap is missing when either start is missing. The fields `first_return_us` and `task_us` measure the gaps between arrivals of task requests 2 and 3 and of the first and last task requests respectively. The total time includes client startup and output draining. Data volume counts encoded task request bodies, with title requests counted separately. No token billing estimate follows. The [synthetic tests](tests/test_concurrency.py) check ambiguous receipts, duplicate jobs, unrelated completions, foreground overlap and interruption boundaries.

[The offline scorer](returns/score_delivery.py) checks all stored schedules, record counts, identities of shared conditions, outcomes and arithmetic. [Tests](tests/test_delivery.py) cover absent and contradictory evidence, repeated job identities, clock sensitivity, the timing union, report boundaries, intervening edits, provisional stops and explicit waits. The drivers print only projected records of invented cases. No prompt, private build identifier or job record from an engineering session is distributed.

Codex assisted with research, analysis and writing.
