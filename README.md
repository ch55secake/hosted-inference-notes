# Hosted Inference Notes

**[ch55secake](https://github.com/ch55secake)** · 28 December 2026

When does another model call help a coding agent produce a better patch? These 92 papers examine how agents read code, share context, choose edits and verify repairs.

## Collected volumes

| Volume | Papers | Pages |
| --- | ---: | ---: |
| [Coding corrections](pdf/coding-corrections.pdf) | 11 | 62 |
| [Earlier edits](pdf/earlier-edits.pdf) | 7 | 50 |
| [Coding investigations](pdf/investigations.pdf) | 3 | 34 |
| [Agent actions](pdf/agent-actions.pdf) | 14 | 94 |
| [Engineering sessions](pdf/engineering-sessions.pdf) | 14 | 119 |
| [OpenCode and agent context](pdf/opencode-repairs.pdf) | 6 | 47 |
| [Frontier coding agents](pdf/frontier-coding-agents.pdf) | 15 | 113 |
| [Edits and file views](pdf/edits-and-file-views.pdf) | 6 | 48 |
| [Context and program repair](pdf/hosted-inference-notes.pdf) | 16 | 124 |

The nine volumes contain 691 pages. Each volume has bookmarks for the papers and their sections. The original paper numbers are preserved so citations still match.

[Reproduction guide](reproduction/README.md) · [Coding corrections explorer](reproduction/coding-corrections/explore.html) · [OpenCode explorer](reproduction/opencode/explore.html) · [Engineering explorer](reproduction/engineering/explore.html) · [Agent actions explorer](reproduction/agent-actions/explore.html) · [Coding investigations explorer](reproduction/investigations/explore.html) · [Earlier edits explorer](reproduction/earlier-edits/explore.html)

Open the HTML files from a downloaded checkout to use the interactive comparisons offline.

## Where to start

- [When two required checks share a turn](pdf/99-two-checks.pdf) — Requesting two independent tests together saved one task request in each of eight short comparisons. In two longer controls the default foreground wait expired before the second verdict. [Compare the waits](reproduction/coding-corrections/explore.html#paired).
- [A terminal can return before a required test starts](pdf/98-required-check.pdf) — In scripted Caelum CLI trials, a stop with a pending check returned 0 of 12 verdicts. The foreground path returned 12 of 12 at the same task and title request counts. [Compare the commands](reproduction/coding-corrections/explore.html#verdict).
- [Which version did a background check test?](pdf/95-background-results.pdf) — A check passed on two values that never coexisted. Every complete version failed. [Move the reads](reproduction/coding-corrections/explore.html#versions) or [run the example](reproduction/coding-corrections/editions/demo.py).
- [Keeping a test’s exit when shortening its output](pdf/93-check-status.pdf) — In an isolated OpenCode client, an ordinary pipeline finished the suite and returned the correct status on 6 of 16 trials. A [bounded reader](reproduction/coding-corrections/checks/window.py) did so on all 16. [Compare the views](reproduction/coding-corrections/explore.html#checks).
- [Distinguishing a progress update from a final answer](pdf/88-answer-phase.pdf) — In 8,972 additional Astra decisions, scanning saved text phases caught all 330 reports with one false alert. Text alone gave 540 false alerts. [Try a withdrawal](reproduction/earlier-edits/explore.html#phase) or [run the offline observer](reproduction/earlier-edits/phase/README.md).
- [Seeing the submitted patch early](pdf/87-patch-previews.pdf) — Of 774 supported submissions, 166 had all their file changes visible. The latest change per path recovered 164, at a cost of 1,305 assessable proposals. [Compare six rules](reproduction/earlier-edits/explore.html#preview).
- [Can a check report an old result on a new file?](pdf/86-incremental-checks.pdf) — A two-file example on TypeScript 7.0.2 reproduced a known stale diagnostic, including false passes. The tested 7.1.2 build agreed with every fresh check. [Run the one-digit example](reproduction/earlier-edits/reuse/minimal.py) or [inspect the grid](reproduction/earlier-edits/explore.html#reuse).
- [Checking a file while the rest of an edit arrives](pdf/85-streamed-checks.pdf) — In 420 local OpenCode trials, every attached verdict matched a fresh check. Rejected edits returned none. [Inspect the paired timings](reproduction/earlier-edits/explore.html#checks) for different file orders, checking costs and gaps.
- [How apparent savings arise](pdf/84-first-write.pdf) — With unchanged runs of 11 and 21 calls, random nonterminal markers give the earlier label a five-call advantage on average. [Try other lengths](reproduction/earlier-edits/explore.html#order).
- [Trying a repair after one search](pdf/79-early-repairs.pdf) — On six of 22 tasks where the agent kept looking, a second solver produced a passing change from numbered search hits alone. [Explore the 24 issues](reproduction/investigations/explore.html) and switch between the original and wider grades.
- [Keeping the intended line](pdf/81-patch-placement.pdf) — Two successful patch calls produced Go programs that failed to compile. Two short location hints restored both intended sites for 17 additional bytes. Try the [offline example](reproduction/investigations/example.py).
- [Small OpenCode observer](pdf/78-light-warnings.pdf) — A client can flag a likely large request before it leaves. The six source modules total 13,403 bytes and can run without a tokenizer vocabulary. Try the [local replay](reproduction/agent-actions/grouping/README.md) on a fictional example or a compatible export.
- [Predicting the next prompt](pdf/72-next-prompt.pdf) — A count using the previous output, reasoning and completed tool results matched prompt growth exactly on 7,922 of 7,925 eligible pairs. [The timing experiment](pdf/73-early-warning.pdf) shows where an observer can deliver the estimate in time. [Other clients](pdf/74-alert-transfer.pdf) have different failure modes.
- [Checking an edit in the same turn](pdf/56-checking-edits.pdf) — On 12 repairs requiring a specific check, separate verification took 61 assistant decisions. Attaching it after each successful edit took 49. Letting the model choose took 48. Fresh input increased by 15% and 27%, respectively. On [six Python tasks with optional inspection](pdf/57-optional-inspection.pdf), automatic inspection saved only 0.37 seconds in total.
- [Replaying an earlier edit](pdf/64-session-replay.pdf) — In a simulation, 300 of 305 incorrect file pairs still showed the correct changed lines. A reader with additional version evidence recovered 1,360 exact pairs out of 2,607, up from 766 using the last checkout alone. It withheld unverified comparisons.
- [When shorter output saves time](pdf/77-generation-time.pdf) — The same action changes project 11.11% less generation and 4.13% less summed decision time. [The tool timing study](pdf/76-tool-latency.pdf) finds an 8.41% upper bound even if every eligible tool finishes up to 30 seconds earlier.
- [Measuring tool latency](pdf/62-tool-clocks.pdf) — Across 1,969 patch calls, the median interval to completion was 11,149 ms from the first input and 11 ms from dispatch. These clocks measure different phases of the same call.
- [Keeping a descriptive session title](pdf/50-session-titles.pdf) — Supplying a title at creation with `opencode run --title` removed one request in each of 16 paired tests with a scripted local provider. All coding request bodies matched. The experiment did not measure billing or speed.
- [Choosing what to attach](pdf/47-automatic-context.pdf) — On 12 JavaScript and Python repairs, automatic excerpts cut tool requests from 127 to 99. Time per verified repair rose from 40.86 to 46.05 seconds.
- [Finding the right code](pdf/43-location-transfer.pdf) — Across 72 Python repair attempts, a short list of likely source locations reduced host operations per passing repair by 14.44%. Reply bytes rose 3.25%.
- [Keeping line numbers accurate](pdf/14-addresses.pdf) — When a tool hid the middle of a file, counting the omitted line breaks raised correctly placed insertions from 96 to 192 out of 192 probes.
- [Deciding when to retry](pdf/34-retry-signals.pdf) — Retrying after a recent shell failure added one success across two replay studies and increased time per success by 10–11%.

## Coding corrections

The new comparison links 41 of 47 previous engineering sessions. In 9,545 decisions we found 13 sequences with a failed check, another edit and a successful retry on identical input. The positions after the agent received the failure occupied 0.08% of summed decision time. [Wider definitions](reproduction/coding-corrections/explore.html#loops) admit much more work, including ordinary inspections and intentional experiments.

A broad search for apparent inactivity covered 20.24% of time. After separating empty decisions, all-error decisions and patches with equal tracked endpoints, the remaining reversals and repetitions accounted for 1.88%. A [five-minute alarm](reproduction/coding-corrections/explore.html#clocks) looked promising until we examined machine sleep. All 33 covered transport alarms disappeared on the adjusted clock. Six lacked coverage.

Which result should the agent trust? Of 113 passing background notices, 67 arrived after another patch. The records establish order but cannot establish which files the program read. In 45 controlled jobs a trusted record of the inputs accepted 21 of 24 current results and none of 21 with different inputs. Three current jobs lacked sufficient evidence. An ordinary observer can [flag an intervening edit](reproduction/coding-corrections/editions/pending.py) without changing the exit.

Independent [build timings](reproduction/coding-corrections/explore.html#delivery) corroborate 61 of those 67 passes. For 36, the build finished more than a second before the last patch ran. In all 36 the recorded assistant message containing that patch had already started.

One prompt can end a step, finish an execution and still have a required result outstanding. In 24 direct OpenCode prompts the first execution success followed the required result in 12. [Tracking the job through delivery](reproduction/coding-corrections/returns/inbox.py) located the intended completion in all 24. A separate [terminal comparison](pdf/98-required-check.pdf) tests the installed Caelum CLI 0.1.380 and OpenCode 2.6.7 with a real Python test. It covers a deliberately scripted stop and leaves the frequency of that behaviour in live work open.

Two independent foreground checks can run concurrently. In eight short comparisons, issuing both together reduced task requests from 32 to 24 while preserving all eight title requests. In [paper 99](pdf/99-two-checks.pdf), one runner waited 124 seconds. The default foreground wait expired in both long controls, leaving the CLI with a running job. The [required result observer](reproduction/coding-corrections/returns/required.py) follows structured returns for an explicit set of checks. Across the 41 sessions, we found no consecutive decisions where each ran just one foreground check and no other tools. This leaves little direct evidence for a general batching speedup.

The eleven studies use existing OpenCode, Longtail-SWE and Terminal-Bench records and 561 isolated client runs with scripted responses. The [review timing experiment](reproduction/coding-corrections/explore.html#review) also considers when to prepare a reversible diff. The experiments have yet to establish a 10% speedup across full engineering tasks.

[Explore the measurements](reproduction/coding-corrections/explore.html) · [Tables](reproduction/coding-corrections/RESULTS.md) · [Reproduction tools](reproduction/coding-corrections/README.md) · [Evidence and limits](reproduction/coding-corrections/EVIDENCE.md)

| No. | Paper | Pages |
| ---: | --- | ---: |
| 89 | [What Accounts for the Calls after an Earlier Edit?](pdf/89-after-writing.pdf) | 6 |
| 90 | [How Often Does a Coding Agent Repair a Failed Check?](pdf/90-correction-loops.pdf) | 6 |
| 91 | [What Does an Unchanged Snapshot Tell Us?](pdf/91-unchanged-state.pdf) | 6 |
| 92 | [When a Coding Agent Waits through Sleep](pdf/92-sleep-clocks.pdf) | 5 |
| 93 | [Preserving the Outcome of a Check in a Short Tool Result](pdf/93-check-status.pdf) | 6 |
| 94 | [When Should a Coding Agent Prepare a Review?](pdf/94-review-timing.pdf) | 5 |
| 95 | [Which Version Did the Background Check Test?](pdf/95-background-results.pdf) | 6 |
| 96 | [Did the Build Finish Before the Edit?](pdf/96-build-delivery.pdf) | 5 |
| 97 | [Is the First Stop the End of a Coding Run?](pdf/97-first-stop.pdf) | 6 |
| 98 | [When a Successful Agent Command Leaves a Test Unresolved](pdf/98-required-check.pdf) | 5 |
| 99 | [When Two Required Checks Share a Turn](pdf/99-two-checks.pdf) | 6 |

## Earlier edits

These seven studies ask when a coding agent has enough evidence to propose a repair, whether acting sooner reduces the cost of a verified result and when a client can begin checking or displaying the work.

In 45 engineering sessions, 177 of 9,970 decisions were later native inspections immediately before a successful patch. Removing all 177 while keeping the first inspection would save 1.00% of summed decision time and 1.89% of generation. One project supplies 160 positions. Duplicating each corresponding edit at its recorded output length would cost more generation than these inspections.

On 144 comparison issues from Longtail-SWE, a rule trained on separate repositories triggered 61 times. One trigger had both the original text of a passing alternative and a later inspection left. Even an unrelated random marker can make shorter attempts appear to write earlier. The paired comparisons include all recorded failures and a control that leaves the runs unchanged.

The first timing experiment used a real OpenCode client and TypeScript compiler with scripted local responses. Across two series, starting on the first complete source file saved 2.57% and 1.86% of the interval to the next request with a 500 ms gap. With the more expensive default library check, the savings were 18.71% and 19.98%. For the whole client process the corresponding savings were 0.47% and 0.51%, then 8.97% and 8.89%. These are controlled timings on generated files. General task-level gains remain unmeasured.

The follow-up used TypeScript 7.1.2 in 424 further client sessions. With two modules, default libraries and a 500 ms gap, starting early saved 11.49% of the request interval with a fresh check and 4.51% with previous compiler state. In the latter comparison the whole client lifetime fell 2.03%. All 416 accepted edits received a result matching a full check. The [two-file reproduction](reproduction/earlier-edits/reuse/README.md) explains why the earlier compiler version was excluded from incremental timings.

The patch and reply studies separate an early preview from a completed answer. A successful check left the same observed revision through a report in 32 of 71 cases. Scanning the saved message phases after an edit found 93 reports with a continuous revision. In 33 matched pairs of scripted OpenCode trials, a provisional observer preserved the request bodies after accounting for temporary paths and session keys. Six of its 24 previews were withdrawn after the label changed or a tool followed. Only the host confirms completion.

[Explore the measurements](reproduction/earlier-edits/explore.html) · [Tables](reproduction/earlier-edits/RESULTS.md) · [Reproduction tools](reproduction/earlier-edits/README.md) · [Evidence and limits](reproduction/earlier-edits/EVIDENCE.md)

| No. | Paper | Pages |
| ---: | --- | ---: |
| 82 | [How Much Time Could an Earlier Edit Save?](pdf/82-earlier-edits.pdf) | 7 |
| 83 | [Can a Coding Agent Tell When It Has Seen Enough Code?](pdf/83-enough-code.pdf) | 7 |
| 84 | [Does Starting an Edit Earlier Mean Less Work?](pdf/84-first-write.pdf) | 7 |
| 85 | [Checking the First File Before a Patch Finishes](pdf/85-streamed-checks.pdf) | 7 |
| 86 | [Can a Coding Agent Trust an Incremental Check on a Proposed Edit?](pdf/86-incremental-checks.pdf) | 8 |
| 87 | [Can a Coding Agent Show the Final Patch Before It Finishes?](pdf/87-patch-previews.pdf) | 7 |
| 88 | [When Does a Progress Update Become a Final Answer?](pdf/88-answer-phase.pdf) | 7 |

## Coding investigations

The same 24 public repairs support two questions. How early can an agent propose a passing change, and when can a tool choose the next file? A third paper follows the proposed changes through the patch tool.

The study solver submitted eight passing repairs after one round. A bounded search supported 15 more. Wider checks left 22 passes, one missed filename and one decline. Removing the conditional fallback returned identical extra evidence on 14 of the 15 additional successes. These were attempts by the investigator using frozen observations. The historical agent solved all 24.

On 28 scripted OpenCode configurations, conditional reads took 84 requests, matching parallel reads and improving on 112 serial requests. In 29 additional configurations, conditional reading used fewer bytes than parallel reading on 19 when only the conditional client advertised the extra tool. It won all 29 with the same tool available on both clients. The definition added 553 bytes per request.

Across 46 retained engineering sessions, only 382 of 10,468 decisions followed another eligible native lookup in the same run. They accounted for 2.00% of summed decision time. One project contributed 349 of the 382 positions.

A separate placement test started from 92 known destinations. The ordinary client reproduced 63 with bare replacement text and all 92 with adaptive adjacent context. A fixed margin also reproduced all 92. Adaptive context used 31.51% fewer patch bytes than that control. In the engineering replay, the projected reduction against the agent’s issued patches amounted to 0.23% of total generation. No general speedup was measured.

[Interactive comparisons](reproduction/investigations/explore.html) · [Source-free placement replay](reproduction/investigations/replay.py) · [Evidence and limits](reproduction/investigations/EVIDENCE.md) · [Reproduction tools](reproduction/investigations/README.md)

| No. | Paper | Pages |
| ---: | --- | ---: |
| 79 | [How Early Can a Coding Agent Propose a Passing Repair?](pdf/79-early-repairs.pdf) | 11 |
| 80 | [When Can a Conditional Lookup Save a Model Request?](pdf/80-conditional-lookups.pdf) | 12 |
| 81 | [Will a Passing Repair Land on the Right Lines?](pdf/81-patch-placement.pdf) | 11 |

## Agent actions

The comparison reuses 47 of the engineering sessions below. Another 25 sessions informed development. Papers 72–73 and 78 also check an earlier set of 255 hosted repairs. Papers 74–75 use existing public submissions. No new hosted inference was required for this volume.

Paper 78 tests a passive warning at 8,192 fresh input units. Across 11,077 decisions the fitted rule caught 519 of 734 large inputs with 13 false alarms. Full local counting caught 528 with 12. In 12 scripted OpenCode 2.6.7 comparisons all 26 expected warnings arrived before dispatch and all 84 paired request bodies matched.

Papers 72–73 measured the original tool estimate and a broader retrospective rule. At the same threshold the tool estimate caught 418 of 420 large inputs in 7,925 eligible pairs, with six false alarms. On all 11,077 decisions it caught 418 of 734 with eleven false alarms. Adding recent compaction and returns after eight hours raised that to 544 of 734 with 13 false alarms. The broader rule is retrospective. In the earlier scripted OpenCode 2.6.7 tests the guarded observer left all 88 paired request bodies unchanged.

The studies establish no general 10% reduction in task time or inference. Shorter actions project 11.11% less generation with full adoption of a free-form representation. Under proportional timing the same changes project 4.13% less summed decision time. The narrower working implementation covers about 0.19% of generation. Moving source lines added 70 fully covered file reads and no additional whole decisions. A longer cache has opposite modeled effects in two public Claude Code submissions.

[Interactive comparisons](reproduction/agent-actions/explore.html) · [Local timing tools](reproduction/agent-actions/waits/README.md) · [Evidence and limitations](reproduction/agent-actions/EVIDENCE.md) · [Reproduction tools](reproduction/README.md)

| No. | Paper | Pages |
| ---: | --- | ---: |
| 65 | [Which Line Numbers Survive an Edit?](pdf/65-line-correspondence.pdf) | 6 |
| 66 | [Where Can a Pending Edit Still Apply?](pdf/66-pending-edits.pdf) | 6 |
| 67 | [Can Local Tool Records Explain a Model Output Counter?](pdf/67-output-audit.pdf) | 6 |
| 68 | [How Much Could Shorter Tool Calls Save?](pdf/68-shorter-actions.pdf) | 7 |
| 69 | [Keeping Individual Tools Visible Behind a Grouped Call](pdf/69-native-actions.pdf) | 6 |
| 70 | [When Does a Repeated Check Save Time?](pdf/70-repeated-checks.pdf) | 5 |
| 71 | [A Repeated File Is Often a New Page](pdf/71-file-service.pdf) | 6 |
| 72 | [Predicting the Next Prompt from Completed Tool Results](pdf/72-next-prompt.pdf) | 6 |
| 73 | [Can a Coding Agent Warn Before the Next Request?](pdf/73-early-warning.pdf) | 8 |
| 74 | [Do Large Input Warnings Transfer Across Coding Agents?](pdf/74-alert-transfer.pdf) | 6 |
| 75 | [What Can Agent Logs Tell Us About Longer Prompt Caching?](pdf/75-cache-duration.pdf) | 8 |
| 76 | [How Much Faster Must a Coding Tool Be?](pdf/76-tool-latency.pdf) | 7 |
| 77 | [When Does Shorter Output Save Time?](pdf/77-generation-time.pdf) | 8 |
| 78 | [Can OpenCode Warn Without a Tokenizer Vocabulary?](pdf/78-light-warnings.pdf) | 9 |

## Engineering sessions

The field studies draw on 72 Caelum-linked OpenCode 2.5.1 sessions from one workstation. They contain 14,556 assistant decisions across 14 projects. Thirty-nine sessions have at least 100 decisions. Paper 53 separately examines 587 public Claude Code and Codex trajectories. Papers 55–57 report 123 live OpenCode 2.6.7 attempts on 41 public or fictional tasks with GPT-6.3 Astra.

A task-level saving can have limited reach. Only 51 of the 14,556 historical decisions met the narrow definition of a separate check immediately after a patch. [Larger search previews](pdf/60-search-expansion.pdf) covered 287 later reads at 20 extra lines per side, but just three whole follow-up decisions. [Changing retained excerpts](pdf/54-retained-lines.pdf) preserved 117 more relevant lines at compaction. The difference fell to three after later lookups.

| No. | Paper | Pages |
| ---: | --- | ---: |
| 51 | [How Much of a Long Coding Session Can an Opening Hint Reach?](pdf/51-session-openings.pdf) | 7 |
| 52 | [Do Three Source Hints Scale to Full Repositories?](pdf/52-repository-scale.pdf) | 8 |
| 53 | [How Much Tool Output Can a Coding Agent Refer to Again?](pdf/53-repeated-evidence.pdf) | 9 |
| 54 | [Which Lines Should a Coding Agent Keep After Compaction?](pdf/54-retained-lines.pdf) | 10 |
| 55 | [Do Better Checkpoint Excerpts Prevent Source Lookups?](pdf/55-repair-continuations.pdf) | 8 |
| 56 | [Can an Editor Return a Verified Check in the Same Decision?](pdf/56-checking-edits.pdf) | 9 |
| 57 | [Will an Agent Check Its Edit Without Being Asked?](pdf/57-optional-inspection.pdf) | 8 |
| 58 | [When a Patch Changes Its Own Context](pdf/58-patch-context.pdf) | 8 |
| 59 | [Can an Exact Patch Produce Two Different Files?](pdf/59-exact-placements.pdf) | 9 |
| 60 | [Can Search Previews Replace the Next Read?](pdf/60-search-expansion.pdf) | 6 |
| 61 | [How Much Context Makes a Patch Unambiguous?](pdf/61-context-margins.pdf) | 8 |
| 62 | [When Does a Coding Tool Actually Start?](pdf/62-tool-clocks.pdf) | 7 |
| 63 | [Can a Display Diff Recover the File It Describes?](pdf/63-display-diffs.pdf) | 8 |
| 64 | [Can an Agent Replay an Earlier Edit from the Final Checkout?](pdf/64-session-replay.pdf) | 14 |

## OpenCode and agent context

Papers 45, 47 and 49 cover 132 live OpenCode 2.6.7 attempts, including a 24-attempt pilot. Paper 46 measures source coverage. Paper 48 examines public Claude and GPT trajectories and replays searches from the repair studies. Paper 50 counts HTTP requests using the real client and scripted responses.

| No. | Paper | Pages |
| ---: | --- | ---: |
| 45 | [Do Source Locations Save Time in OpenCode?](pdf/45-opencode-locations.pdf) | 8 |
| 46 | [How Much Code Fits in a Repair Prompt?](pdf/46-source-excerpts.pdf) | 8 |
| 47 | [Can an Automatic Attachment Save a Model Step?](pdf/47-automatic-context.pdf) | 8 |
| 48 | [How Many Coding Agent Decisions Are Just Lookups?](pdf/48-lookup-decisions.pdf) | 8 |
| 49 | [How Much Guidance Does a Code Search Tool Need?](pdf/49-mcp-guidance.pdf) | 7 |
| 50 | [Can a Session Title Save a Provider Request?](pdf/50-session-titles.pdf) | 8 |

## Frontier coding agents

| No. | Paper | Pages |
| ---: | --- | ---: |
| 30 | [How Much Can Retry Order Save in Coding Agents?](pdf/30-verified-retries.pdf) | 11 |
| 31 | [Does a Running Command Need Another Model Call?](pdf/31-waiting.pdf) | 7 |
| 32 | [Can Specification Length Guide Reasoning Effort in Coding Agents?](pdf/32-reasoning-effort.pdf) | 8 |
| 33 | [Eliminating a Utility Launch from Literal File Writes](pdf/33-literal-writes.pdf) | 5 |
| 34 | [Can Shell Exit Codes Tell a Coding Agent When to Retry?](pdf/34-retry-signals.pdf) | 8 |
| 35 | [Explicit Waits and the Time Cost of Retry Order](pdf/35-explicit-waits.pdf) | 6 |
| 36 | [Recovering Claude Code Cost Estimates from Cache Writes](pdf/36-cache-accounting.pdf) | 7 |
| 37 | [Can Better Failure Reports Save a Repair Agent a Source Lookup?](pdf/37-failing-paths.pdf) | 7 |
| 38 | [Batching File Reads from Coding Agents](pdf/38-batched-reads.pdf) | 7 |
| 39 | [When Should a Coding Agent Switch Configurations on a Retry?](pdf/39-switch-or-repeat.pdf) | 9 |
| 40 | [Can Two Reruns Guide a Coding Agent Configuration Change?](pdf/40-two-reruns.pdf) | 7 |
| 41 | [Can a List of Source Locations Replace a Search?](pdf/41-source-locations.pdf) | 7 |
| 42 | [Which Claude Code Settings Change Tool Use?](pdf/42-claude-settings.pdf) | 8 |
| 43 | [Do Short Source Lists Help on New Packages?](pdf/43-location-transfer.pdf) | 8 |
| 44 | [Do Instructions to Batch Work Reduce Coding Agent Interactions?](pdf/44-batching-instructions.pdf) | 8 |

## Edits and file views

| No. | Paper | Pages |
| ---: | --- | ---: |
| 18 | [Can a Repair Agent Skip the First Request?](pdf/18-first-request.pdf) | 8 |
| 22 | [Can the Replacement Predict the Rest of an Edit?](pdf/22-edit-suffix.pdf) | 7 |
| 23 | [When Can a Coding Agent Reuse a File View?](pdf/23-file-ranges.pdf) | 7 |
| 24 | [When Several Local Repairs Pass the Examples](pdf/24-stable-edits.pdf) | 11 |
| 25 | [Can Request and Reply Share a Compressor?](pdf/25-shared-compression.pdf) | 8 |
| 26 | [How Much Does It Cost to Remember an Edit?](pdf/26-edit-spans.pdf) | 7 |

## Context and program repair

| No. | Paper | Pages |
| ---: | --- | ---: |
| 01 | [Canopy: buying time with a shared prefix](pdf/01-canopy.pdf) | 8 |
| 02 | [The price of a second window](pdf/02-second-window.pdf) | 7 |
| 03 | [Reasoning across an expired prefix](pdf/03-expired-prefix.pdf) | 7 |
| 04 | [What is a second trajectory worth?](pdf/04-second-trajectory.pdf) | 6 |
| 05 | [The coverage ceiling](pdf/05-coverage-ceiling.pdf) | 6 |
| 06 | [One missing import](pdf/06-missing-import.pdf) | 6 |
| 07 | [The price of a passing patch](pdf/07-passing-patch.pdf) | 7 |
| 08 | [What Survives a Model Handoff?](pdf/08-handoff.pdf) | 9 |
| 09 | [When Do Two Files Need to Share a Context Window?](pdf/09-joint-context.pdf) | 8 |
| 10 | [When the Repair Model Never Sees the Edit](pdf/10-repair-controls.pdf) | 8 |
| 11 | [Can a Rejected Program Identify the Right Repair?](pdf/11-rejected-program.pdf) | 7 |
| 12 | [How Much Time Can Perfect Tool-Result Prediction Save?](pdf/12-lookahead.pdf) | 4 |
| 13 | [Who Should Submit the Patch?](pdf/13-finalization.pdf) | 11 |
| 14 | [Can a Coding Agent Trust a Line Number?](pdf/14-addresses.pdf) | 11 |
| 15 | [Where Should a Coding Agent Search After a Failed Repair?](pdf/15-repair-search.pdf) | 10 |
| 16 | [How Many Tokens Does a Row Address Need?](pdf/16-row-labels.pdf) | 9 |

## Credits and archive

Codex assisted with research, analysis and writing.

The [reproduction directory](reproduction/README.md) contains selected scripts, offline controls and supporting measurements. The [research archive](https://github.com/ch55secake/hosted-inference-notes/tree/93fb6ffa2924501d3a2c99cf6a277e577c03bde6) preserves the original LaTeX files, supporting data and verification scripts.
