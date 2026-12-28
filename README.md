# Hosted Inference Notes

**[ch55secake](https://github.com/ch55secake)** · 28 December 2026 · [92 papers in nine volumes](#collected-volumes) · [Reproduction guide](reproduction/README.md)

**What actually helps a coding agent?** The most useful findings concern edits that change the wrong lines and tests that finish without a verdict reaching the user. Across these studies we did not establish a general 10% speedup on complete engineering tasks. Cutting the number of tool calls sometimes made a verified repair slower.

## Where to start

Three rules are worth including in `AGENTS.md`.

> Use enough exact context to identify the edit site. Inspect the resulting diff for changes outside the intended lines.
>
> Let required checks finish. Shorten the displayed log while preserving each command’s exit status. Report any result that is still pending.
>
> If an input changed while a check was running, verify which version it tested or rerun it on the final version.

**Why these rules matter**

- **A successful patch can land in the wrong place.** On 92 known edit sites, bare replacements reproduced 63. Adding enough adjacent context reproduced all 92. [Paper 81](pdf/81-patch-placement.pdf) · [Five-line example](reproduction/investigations/example.py)
- **A green pipeline can hide a failed test.** A plain pipeline ending in `tail` can mask the test’s exit. Even with `pipefail`, `head` can stop the producer early. In a generated suite, plain pipelines preserved completion and status in 6 of 24 trials. A reader that drained the output and kept the producer’s exit did so in all 24. [Paper 93](pdf/93-check-status.pdf) · [Bounded log reader](reproduction/coding-corrections/checks/window.py)
- **A check can pass on files that never existed together.** Three complete versions produced 22, 21 and 19. A check expecting 20 passed by reading one value before an edit and another afterwards. In the session records, 67 of 113 passing notices followed another patch. The logs cannot tell us how many results were stale. [Paper 95](pdf/95-background-results.pdf) · [Run the example](reproduction/coding-corrections/editions/demo.py)

The studies tested these failure modes. The effect of adding this wording to `AGENTS.md` remains unmeasured.

## What to raise upstream

[Release checks and minimal examples](reproduction/regressions/README.md) use real clients with scripted local replies. We have not measured how often an autonomous agent triggers these cases.

| Priority | Reproduced behaviour | Suggested change |
| --- | --- | --- |
| 1 · OpenCode 2.6.7 | A [patch with no additions or deletions](reproduction/regressions/README.md#patch-context) moved a Python assignment out of an `if` block. | Preserve matched context from the file or reject the mismatch. [Paper 58](pdf/58-patch-context.pdf) |
| 2 · Caelum CLI 0.1.395 | The [CLI exited with status 0](reproduction/regressions/README.md#required-checks) after “Check submitted.” Neither the pass nor the failure reached the terminal. A long foreground check also outlasted the default wait. | Track each required job through delivery and the reply. Expose incomplete work at a deadline. [Paper 97](pdf/97-first-stop.pdf), [98](pdf/98-required-check.pdf) and [99](pdf/99-two-checks.pdf) |
| 3 · OpenCode 2.6.7 | The [Agent Client Protocol diff](reproduction/regressions/README.md#completed-acp-diffs) reported identical previous text for two files that differed by four spaces. Both deletions succeeded. | Keep exact text for the client or omit a diff that cannot be verified. [Paper 63](pdf/63-display-diffs.pdf) |

**Already tracked.** [OpenHands PR #6836](https://github.com/OpenHands/software-agent-sdk/pull/6836) covers the clipped line numbers in [paper 14](pdf/14-addresses.pdf). The useful contribution is a regression test for insertions after the cut. [TypeScript issue #4664](https://github.com/microsoft/typescript-go/issues/4664) covers the stale diagnostic in [paper 86](pdf/86-incremental-checks.pdf). The tested 7.1.2 build agreed with all 288 fresh comparisons.

## Where the savings stop

- **Automatic context.** In 12 OpenCode repairs with GPT-6.3 Astra, attaching excerpts cut tool requests from 127 to 99. All repairs passed in both conditions, but mean time per pass rose from 40.86 to 46.05 seconds. [Paper 47](pdf/47-automatic-context.pdf)
- **Grouping checks.** In eight scripted pairs, issuing two independent checks together cut task requests from 32 to 24. Only four of 41 archived sessions contained decisions with multiple foreground checks. All 30 such decisions already showed overlap. We found no consecutive turns each devoted to a single foreground check. [Paper 99](pdf/99-two-checks.pdf)
- **Measuring speed.** Across 1,969 patch calls the median time to completion was 11,149 ms from the first streamed input and 11 ms from tool dispatch. Separate generation from tool execution and compare elapsed time per verified result, including failures. [Paper 62](pdf/62-tool-clocks.pdf) · [Timing tool](reproduction/engineering/clocks/inspect_export.py)

## Collected volumes

The nine volumes total 691 pages. Each PDF has bookmarks. The paper lists below keep the original numbers for citation. Each HTML explorer works offline in a downloaded checkout. The [reproduction guide](reproduction/README.md) maps the six explorers to the studies.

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

## Coding corrections

A client can return success while a required test is still running. In the [original Caelum CLI 0.1.380 experiment](pdf/98-required-check.pdf), 0 of 12 pending cases printed a verdict. All 12 foreground controls did. [Compare the waits](reproduction/coding-corrections/explore.html#paired) or inspect the [required job observer](reproduction/coding-corrections/returns/required.py).

[Explorer](reproduction/coding-corrections/explore.html) · [Tables](reproduction/coding-corrections/RESULTS.md) · [Reproduction tools](reproduction/coding-corrections/README.md) · [Evidence and limits](reproduction/coding-corrections/EVIDENCE.md)

<details>
<summary>Browse 11 papers</summary>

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

</details>

## Earlier edits

Treat early answers as provisional. In 33 paired client trials, six of 24 previews were withdrawn when a later tool or a new message label changed their meaning. [Try a withdrawal](reproduction/earlier-edits/phase/README.md).

[Explorer](reproduction/earlier-edits/explore.html) · [Tables](reproduction/earlier-edits/RESULTS.md) · [Reproduction tools](reproduction/earlier-edits/README.md) · [Evidence and limits](reproduction/earlier-edits/EVIDENCE.md)

<details>
<summary>Browse 7 papers</summary>

| No. | Paper | Pages |
| ---: | --- | ---: |
| 82 | [How Much Time Could an Earlier Edit Save?](pdf/82-earlier-edits.pdf) | 7 |
| 83 | [Can a Coding Agent Tell When It Has Seen Enough Code?](pdf/83-enough-code.pdf) | 7 |
| 84 | [Does Starting an Edit Earlier Mean Less Work?](pdf/84-first-write.pdf) | 7 |
| 85 | [Checking the First File Before a Patch Finishes](pdf/85-streamed-checks.pdf) | 7 |
| 86 | [Can a Coding Agent Trust an Incremental Check on a Proposed Edit?](pdf/86-incremental-checks.pdf) | 8 |
| 87 | [Can a Coding Agent Show the Final Patch Before It Finishes?](pdf/87-patch-previews.pdf) | 7 |
| 88 | [When Does a Progress Update Become a Final Answer?](pdf/88-answer-phase.pdf) | 7 |

</details>

## Coding investigations

A conditional read matched the request count of parallel reads in 28 scripted comparisons. Its new tool definition added 553 bytes per request. [Compare the strategies](reproduction/investigations/explore.html).

[Explorer](reproduction/investigations/explore.html) · [Source-free placement replay](reproduction/investigations/replay.py) · [Evidence and limits](reproduction/investigations/EVIDENCE.md) · [Reproduction tools](reproduction/investigations/README.md)

<details>
<summary>Browse 3 papers</summary>

| No. | Paper | Pages |
| ---: | --- | ---: |
| 79 | [How Early Can a Coding Agent Propose a Passing Repair?](pdf/79-early-repairs.pdf) | 11 |
| 80 | [When Can a Conditional Lookup Save a Model Request?](pdf/80-conditional-lookups.pdf) | 12 |
| 81 | [Will a Passing Repair Land on the Right Lines?](pdf/81-patch-placement.pdf) | 11 |

</details>

## Agent actions

A [small local observer](reproduction/agent-actions/grouping/README.md) identified 519 of 734 large inputs with 13 false alarms in a retrospective evaluation. A warning gives a client time to act. Its effect on spending remains unmeasured.

[Explorer](reproduction/agent-actions/explore.html) · [Local timing tools](reproduction/agent-actions/waits/README.md) · [Evidence and limits](reproduction/agent-actions/EVIDENCE.md) · [Reproduction tools](reproduction/agent-actions/README.md)

<details>
<summary>Browse 14 papers</summary>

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

</details>

## Engineering sessions

The field data cover 14,556 decisions in 72 Caelum-linked OpenCode sessions across 14 projects on one workstation. Expanding search previews by 20 lines on each side covered 287 later reads but only three complete follow-up decisions.

[Explorer](reproduction/engineering/explore.html) · [Reproduction tools](reproduction/engineering/README.md) · [Timing example](reproduction/engineering/clocks/example-report.json)

<details>
<summary>Browse 14 papers</summary>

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

</details>

## OpenCode and agent context

Keep descriptive names. If a launcher already has one, `opencode run --title` avoided one naming request in each of 16 scripted pairs. All coding request bodies matched. The test measured neither billing nor speed.

[Explorer](reproduction/opencode/explore.html) · [Reproduction tools](reproduction/opencode/README.md)

<details>
<summary>Browse 6 papers</summary>

| No. | Paper | Pages |
| ---: | --- | ---: |
| 45 | [Do Source Locations Save Time in OpenCode?](pdf/45-opencode-locations.pdf) | 8 |
| 46 | [How Much Code Fits in a Repair Prompt?](pdf/46-source-excerpts.pdf) | 8 |
| 47 | [Can an Automatic Attachment Save a Model Step?](pdf/47-automatic-context.pdf) | 8 |
| 48 | [How Many Coding Agent Decisions Are Just Lookups?](pdf/48-lookup-decisions.pdf) | 8 |
| 49 | [How Much Guidance Does a Code Search Tool Need?](pdf/49-mcp-guidance.pdf) | 7 |
| 50 | [Can a Session Title Save a Provider Request?](pdf/50-session-titles.pdf) | 8 |

</details>

## Frontier coding agents

For Claude Code cost estimates, preserve the split between five-minute and one-hour cache writes. Assuming every write lasted five minutes understated the recorded client estimates by $91.85 across 108 runs. The study did not examine invoices.

[Selected tools](reproduction/earlier/README.md) · [Historical supplement](https://github.com/ch55secake/hosted-inference-notes/tree/93fb6ffa2924501d3a2c99cf6a277e577c03bde6/supplement)

<details>
<summary>Browse 15 papers</summary>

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

</details>

## Edits and file views

Check the file version before reusing a previous view. A cache that invalidated a path only on editor writes gave 34 wrong answers in 8,037 attempts on archived OpenHands trajectories.

<details>
<summary>Browse 6 papers</summary>

| No. | Paper | Pages |
| ---: | --- | ---: |
| 18 | [Can a Repair Agent Skip the First Request?](pdf/18-first-request.pdf) | 8 |
| 22 | [Can the Replacement Predict the Rest of an Edit?](pdf/22-edit-suffix.pdf) | 7 |
| 23 | [When Can a Coding Agent Reuse a File View?](pdf/23-file-ranges.pdf) | 7 |
| 24 | [When Several Local Repairs Pass the Examples](pdf/24-stable-edits.pdf) | 11 |
| 25 | [Can Request and Reply Share a Compressor?](pdf/25-shared-compression.pdf) | 8 |
| 26 | [How Much Does It Cost to Remember an Edit?](pdf/26-edit-spans.pdf) | 7 |

</details>

## Context and program repair

Audit whether an attempted repair ever reached the model. In a 413-task replay, falling back to a multi-file view when the first file had no proposed edit raised DeepSeek resolutions from 180 to 206. All 26 gains were on tasks with no first request recorded.

[Line address correction](reproduction/earlier/address/openhands-line-addresses.patch) · [Selected tools](reproduction/earlier/README.md)

<details>
<summary>Browse 16 papers</summary>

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

</details>

## Credits and archive

**Author** · [ch55secake](https://github.com/ch55secake)

Codex assisted with research, analysis and writing.

The [reproduction directory](reproduction/README.md) contains selected scripts, offline controls and supporting measurements. The [research archive](https://github.com/ch55secake/hosted-inference-notes/tree/93fb6ffa2924501d3a2c99cf6a277e577c03bde6) preserves the original LaTeX files, supporting data and verification scripts.
