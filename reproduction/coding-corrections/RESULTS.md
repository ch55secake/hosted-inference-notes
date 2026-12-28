# Coding corrections in numbers

[Research guide](README.md) · [Evidence](EVIDENCE.md) · [Interactive explorer](explore.html) · [Volume](../../pdf/coding-corrections.pdf)

All percentages use the displayed frame. The clock sums cover decisions and can include overlap or machine sleep. A measured share of prior work is not a prediction of savings. Different screens can describe the same step.

## 89 · Calls after the first apparent write

Each row compares the attempt writing earlier with the one writing later on the same issue. Counts are signed totals. The first apparent write belongs to the second segment. The last column counts only later nonterminal positions after a recognised adverse check, with zero positions on unmarked attempts.

| Model | Runs | Pairs | Before | From write | Total | Marked pairs alone | After signal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Opus 5.5 | 0 / 1 | 118 | -584 | 419 | -165 | 364 | 144 |
| Claude Opus 5.5 | 0 / 2 | 113 | -558 | 411 | -147 | 168 | 31 |
| Claude Opus 5.5 | 1 / 2 | 120 | -524 | 11 | -513 | 14 | 159 |
| GPT-6.1 Sol | 0 / 1 | 107 | -245 | -7 | -252 | 71 | 95 |
| GPT-6.1 Sol | 0 / 2 | 96 | -211 | -33 | -244 | 31 | 168 |
| GPT-6.1 Sol | 1 / 2 | 97 | -204 | 230 | 26 | 44 | 6 |

The comparison uses 144 issues across 92 repositories. Pairs share runs. Changing the landmark to a reported patch path is a retrospective diagnostic.

## 90 · Rechecks on the same input

A window starts at the failing check and ends just before the successful retry. The first edit and the final check remain outside it. The second row in each panel charges only decisions after the failure became observable.

| Frame | Window | Decisions | Seconds | Time | Generation | Fresh input |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| strict | Identical input | 9 | 95.093 | 0.04% | 0.02% | 0.02% |
| strict | After the result | 6 | 36.881 | 0.01% | 0.01% | 0.01% |
| strict | Repeated failure | 0 | 0.000 | 0.00% | 0.00% | 0.00% |
| strict | Command and directory | 9 | 95.093 | 0.04% | 0.02% | 0.02% |
| strict | Wider grammar | 9 | 95.093 | 0.04% | 0.02% | 0.02% |
| strict | Any check passes | 23 | 355.819 | 0.14% | 0.20% | 0.13% |
| strict | All shell commands | 99 | 1,517.394 | 0.60% | 0.78% | 0.41% |
| strict | Entire remaining run | 312 | 5,805.079 | 2.31% | 2.77% | 1.25% |
| notices | Identical input | 62 | 585.755 | 0.23% | 0.35% | 0.36% |
| notices | After the result | 32 | 205.384 | 0.08% | 0.11% | 0.18% |
| notices | Repeated failure | 0 | 0.000 | 0.00% | 0.00% | 0.00% |
| notices | Command and directory | 111 | 1,496.188 | 0.60% | 0.82% | 0.82% |
| notices | Wider grammar | 116 | 1,557.535 | 0.62% | 0.87% | 0.85% |
| notices | Any check passes | 246 | 3,610.267 | 1.44% | 2.47% | 2.11% |
| notices | All shell commands | 250 | 3,503.976 | 1.40% | 2.02% | 1.54% |
| notices | Entire remaining run | 1,122 | 35,208.431 | 14.03% | 10.55% | 7.88% |

The notices frame accepts a completion notice bound to an earlier asynchronous request. The strict frame breaks at every other event. Wider and all-shell rules use the command and working directory. Entire remaining runs need no successful recheck.

| Panel | Sessions | Decisions | Check results | Nonzero | After edit | Closed | Time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Comparison | 41 | 9,545 | 556 | 83 | 76 | 13 | 0.23% |
| Later | 22 | 2,392 | 71 | 40 | 38 | 1 | 0.04% |
| Other projects | 19 | 7,153 | 485 | 43 | 38 | 12 | 0.33% |
| Development | 25 | 3,479 | 193 | 82 | 79 | 26 | 5.13% |
| Mixed roots | 6 | 8,258 | 590 | 107 | 105 | 18 | 1.49% |
| New | 3 | 222 | 14 | 7 | 7 | 2 | 8.78% |

The comparison combines Later and Other projects. Six members of the prior 47-session comparison are missing. Only target-model stretches count in mixed roots.

| Weight | Original | Missing | Observed exact | Lower | Upper | Needed from missing for 10% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decisions | 11,077 | 1,532 | 62 | 0.56% | 14.39% | 68.26% |
| Elapsed ms | 280,292,307 | 29,299,714 | 585,755 | 0.21% | 10.66% | 93.66% |
| Generated tokens | 5,362,987 | 890,413 | 15,616 | 0.29% | 16.89% | 58.48% |
| Fresh input | 34,220,149 | 5,424,449 | 103,427 | 0.30% | 16.15% | 61.18% |

The bounds allow none or all of the missing mass to be in exact windows. The last column divides the gap to one tenth of the original total by the missing weight. Values above 100% would be infeasible.

## 91 · Apparent inactivity

The same 9,545 decisions include 9,537 timed records. The capped clock limits every decision to one minute in both numerator and denominator.

| Screen | Decisions | Time | Capped | Generation | Fresh input |
| --- | ---: | ---: | ---: | ---: | ---: |
| Returns to a version | 181 | 1.90% | 1.73% | 1.53% | 0.67% |
| Clean patch changes | 5 | 0.01% | 0.02% | 0.02% | 0.01% |
| All visible replies repeated | 10 | 0.02% | 0.03% | 0.01% | 0.02% |
| Repeated native, stable and silent | 0 | 0.00% | 0.00% | 0.00% | 0.00% |
| Every tool errored | 35 | 4.65% | 0.76% | 0.46% | 0.13% |
| Patch with equal endpoints | 188 | 1.63% | 2.63% | 3.86% | 1.42% |
| No text or tool | 43 | 12.08% | 1.15% | 0.00% | 0.00% |
| Union of broad flags | 451 | 20.24% | 6.22% | 5.75% | 2.20% |
| Union with exact corrections | 511 | 20.47% | 6.59% | 6.09% | 2.55% |
| Reversals and repeats outside other flags | 185 | 1.88% | 1.68% | 1.44% | 0.65% |
| Residual plus exact corrections | 246 | 2.11% | 2.05% | 1.79% | 1.01% |
| Residual plus positions after the result | 216 | 1.96% | 1.81% | 1.55% | 0.83% |

Equal tracked endpoints can conceal real changes. The residual removes empty, all-error and equal-endpoint patch decisions from the broad union. The last two rows add windows to that residual, charging shared positions once. These sets still include potentially useful observations.

## 92 · A deadline on the stream

The alarm starts at the first token and stops at dispatch or stream end. All alarms use a strict threshold. The lead is measured to stream end on transport failures.

| Seconds | Transport | Other | Lead in seconds | Total time share |
| --- | ---: | ---: | ---: | ---: |
| 30 | 39 | 704 | 40,035.711 | 15.95% |
| 60 | 39 | 128 | 38,865.711 | 15.48% |
| 120 | 39 | 14 | 36,525.711 | 14.55% |
| 180 | 39 | 5 | 34,185.711 | 13.62% |
| 300 | 39 | 1 | 29,505.711 | 11.76% |
| 450 | 39 | 1 | 23,655.711 | 9.42% |
| 600 | 38 | 1 | 17,845.977 | 7.11% |
| 900 | 38 | 1 | 6,445.977 | 2.57% |

At 300 seconds the power record brackets 33 of 39 transport alarms. Six are unresolved. The short convention ends a sleep at the first recorded return. The extended convention continues to a full wake. A positive margin expands each exclusion at both ends.

| Convention | Margin in ms | Covered | Still cross 300 s | Remaining seconds in coverage | Uncovered |
| --- | ---: | ---: | ---: | ---: | ---: |
| extended | -2000 | 33 | 0 | 0.000 | 6 |
| extended | 0 | 33 | 0 | 0.000 | 6 |
| extended | 2000 | 33 | 0 | 0.000 | 6 |
| short | -2000 | 33 | 0 | 0.000 | 6 |
| short | 0 | 33 | 0 | 0.000 | 6 |
| short | 2000 | 33 | 0 | 0.000 | 6 |

A repeat extraction of the host history changed some background-wake classifications. Each row uses the same 41 sessions. A start counts only when the last transition was a background wake immediately following sleep.

| Extraction | Durations | Matched | Starts | Transport | Normal | Normal before full wake |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First | 828 | 824 | 171 | 33 | 138 | 137 |
| Repeat | 826 | 823 | 164 | 32 | 132 | 131 |

On the second extraction we required a unique positive duration agreeing exactly with the first return. The following sensitivity reduces each end of those exclusions. All figures refer to the same covered transport alarms.

| Trim per end in ms | Covered | Alarm during sleep | Still eligible | Longest adjusted interval in seconds |
| --- | ---: | ---: | ---: | ---: |
| 0 | 33 | 33 | 0 | 61.734 |
| 2000 | 33 | 33 | 0 | 69.734 |

## 93 · Preserving a check’s outcome

All 216 client tests are local, scripted and independent of model inference. Correct requires reaching the end and reporting the producer’s exit. Bounded views must also meet their display checks. The direct control requests the whole result once per suite. Each display method has separate head and tail cells in the first two series.

| Series | Method | Trials | Finished | Exit agrees | Correct | Mean result bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Generated diagnostic | Plain pipeline | 24 | 18 | 8 | 6 | 405.5 |
| Generated diagnostic | Pipefail | 24 | 18 | 18 | 18 | 415.8 |
| Generated diagnostic | Full drain and pipefail | 24 | 24 | 24 | 24 | 414.2 |
| Generated diagnostic | Capped reader | 24 | 24 | 24 | 24 | 414.2 |
| Python unittest | Direct | 8 | 8 | 8 | 8 | 27,156.5 |
| Python unittest | Plain pipeline | 16 | 10 | 8 | 6 | 476.0 |
| Python unittest | Pipefail | 16 | 10 | 10 | 10 | 484.9 |
| Python unittest | Full drain and pipefail | 16 | 16 | 16 | 16 | 482.5 |
| Python unittest | Capped reader | 16 | 16 | 16 | 16 | 482.5 |
| Filtered unittest | Plain pipeline | 12 | 8 | 6 | 4 | 261.5 |
| Filtered unittest | Pipefail | 12 | 8 | 4 | 4 | 268.7 |
| Filtered unittest | Full drain and pipefail | 12 | 12 | 8 | 8 | 265.8 |
| Filtered unittest | Separate statuses | 12 | 12 | 12 | 12 | 265.8 |

The search series uses a literal grep filter. Separate statuses allow an empty search to coexist with a successful check. One completion marker prevents credit for a lucky exit code after early termination.

| Archive | Candidates | Adverse with success | Head or tail mention | After search | Simple shape | Adverse in simple |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Opus 5.5 | 1,710 | 168 | 1,537 | 284 | 66 | 14 |
| GPT-6.1 Sol | 1,381 | 141 | 388 | 3 | 0 | 0 |
| Codex · GPT-6.3 Astra | 265 | 0 | 17 | 0 | 0 | 0 |
| Claude Code · Opus 5.6 | 352 | 47 | 232 | 18 | 1 | 0 |
| Claude Code · Sonnet 5.6 | 320 | 33 | 214 | 16 | 10 | 1 |
| OpenCode comparison | 495 | 1 | 9 | 0 | 5 | 0 |

Candidates meet the whole-command or producer screen. A candidate can contain several actions. A diagnostic beside success is a clue and cannot by itself establish a mistaken outcome.

## 94 · Preparing a review

The stricter version chain contains 1,170 changes and 83 eligible reports. Times use a stored-row proxy. The last column assumes a 250 ms job with 100 ms notification lag and sums the preparation that could overlap the response.

| Rule | Started | Kept | Discarded | Median lead in ms | At least 250 ms | Overlap in ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| On the edit | 1170 | 83 | 1087 | 65,904 | 83 | 20750 |
| First token | 1065 | 83 | 982 | 61,287 | 83 | 20750 |
| Text row | 129 | 83 | 46 | 3,927 | 80 | 20209 |
| Final label | 83 | 83 | 0 | 31 | 0 | 190 |
| Wait 250 ms | 85 | 77 | 8 | 2,554 | 74 | 18775 |
| 250 ms or label | 91 | 83 | 8 | 2,467 | 74 | 18775 |
| 500 ms or label | 89 | 83 | 6 | 2,158 | 74 | 18313 |
| 1 s or label | 87 | 83 | 4 | 1,547 | 66 | 16475 |
| 2 s or label | 85 | 83 | 2 | 524 | 50 | 12903 |

The 20 visibility trials and 18 observer pairs measure a scripted local client. Of 12 paced valid previews all were ready before the stop. Three further paced previews were withdrawn. The three unpaced leads include one late result.

## 95 · Which version did a background check test?

A crossing means at least one successful single native patch follows launch and precedes the linked notice. We lack historical read versions and process finish times. The last two columns count reports. A newer pass can be any recognised verification launched after the last intervening edit.

| Panel | Linked | Passes | Crossing passes | Reports | With crossing pass | No newer pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Comparison | 169 | 113 | 67 | 445 | 40 | 16 |
| Later | 47 | 16 | 12 | 43 | 10 | 3 |
| Other projects | 122 | 97 | 55 | 402 | 30 | 13 |
| Development | 66 | 28 | 22 | 260 | 15 | 6 |
| Mixed roots | 204 | 137 | 65 | 283 | 22 | 9 |
| New | 6 | 3 | 2 | 3 | 1 | 0 |

The controlled study has 45 jobs in three blocks of 15 schedules. Of these, 24 read the receiving version and 21 read different inputs. Each rule is applied to these same jobs. Wrong means the accepted exit disagrees with the test on the receiving version.

| Rule | Current accepted | Different accepted | Current withheld | Wrong | False pass |
| --- | ---: | ---: | ---: | ---: | ---: |
| Apply every exit | 24 | 21 | 0 | 18 | 12 |
| Withhold all | 0 | 0 | 24 | 0 | 0 |
| No edit | 9 | 0 | 15 | 0 | 0 |
| No relevant edit | 12 | 0 | 12 | 0 | 0 |
| Equal inputs at both ends | 15 | 3 | 9 | 3 | 0 |
| Compare at output | 21 | 3 | 3 | 3 | 3 |
| Compare at delivery | 21 | 0 | 3 | 0 | 0 |

A trusted comparison at delivery withheld three current jobs without evidence of complete inputs. The recorded exit stays intact. These constructed schedules test attribution and provide no estimate of the prevalence of stale results.

## 96 · Did the build finish before the edit?

Start with all matched background checks. Clean text stops still break the sequence. Direct means a recognised Nova invocation. A usable link requires unique arguments and time, directory, exit and feasible duration, with no contradictory history number. Confirmation also requires an explicit matching number in the returned text.

| Group | Checks | Direct | One candidate | Missing exit | Usable | Confirmed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Comparison | 169 | 159 | 159 | 5 | 154 | 150 |
| Later | 47 | 47 | 47 | 4 | 43 | 43 |
| Other projects | 122 | 112 | 112 | 1 | 111 | 107 |
| Development | 66 | 63 | 63 | 1 | 62 | 62 |
| Mixed roots | 204 | 30 | 30 | 0 | 30 | 27 |
| New | 6 | 6 | 6 | 0 | 6 | 6 |

In the comparison, candidate counts were 152, 159, 159 and 157 at upper offsets of 100, 200, 500 and 2,000 ms. Both 30-second displacements gave zero background candidates. Of 387 foreground checks, 167 had unique candidates, 166 usable links and 153 confirmed links.

The next table starts with the 67 passing results that arrived after at least one further patch. Before and after refer to the last such patch, using one second of margin. The first patch is a separate comparison. In root uses the recorded working directory to resolve relative paths.

| Group | Passing crossings | Confirmed | Before first | Before last | After last | In root |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Comparison | 67 | 61 | 25 | 36 | 23 | 26 |
| Later | 12 | 12 | 4 | 5 | 6 | 3 |
| Other projects | 55 | 49 | 21 | 31 | 17 | 23 |
| Development | 22 | 20 | 5 | 9 | 10 | 6 |
| Mixed roots | 65 | 12 | 10 | 11 | 0 | 11 |
| New | 2 | 2 | 1 | 1 | 1 | 1 |

| Margin in ms | Before message | Before token | Before tool creation | Before dispatch | After completion | Other decision possible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 5 | 18 | 36 | 25 | 1 |
| 100 | 0 | 5 | 18 | 36 | 25 | 1 |
| 1000 | 0 | 3 | 17 | 36 | 23 | 1 |
| 2000 | 0 | 2 | 15 | 36 | 21 | 1 |

The first five counts concern the 61 confirmed passing crossings. The last column counts all confirmed results with a subsequent intervening decision created after estimated finish plus the margin. One of 150 results qualifies throughout. It was a failure. Its three decisions total 48.673 seconds. No evidence of recoverable time follows from that sum.

With a one-second margin, 37 reporting stretches contained a confirmed passing crossing, 23 included a pass before the last patch and eight included such a pass without a newer observed passing check. Only two of the original 67 had an exact repeat before the next patch. One failed. A changed substring occurred near an error. The full source row and its coordinate did not match.

## 97 · Is the first stop the end of a coding run?

Here a normal report can be followed by another assistant decision before the next break. Linked continuations require a completed shell notice between those two positions. A user message always breaks the stretch.

| Group | Reports | With job | Resumed | Linked | Decisions | Tools | Patches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Comparison | 445 | 33 | 5 | 4 | 30 | 79 | 1 |
| Later | 43 | 5 | 0 | 0 | 0 | 0 | 0 |
| Other projects | 402 | 28 | 5 | 4 | 30 | 79 | 1 |
| Development | 260 | 35 | 5 | 2 | 15 | 35 | 0 |
| Mixed roots | 283 | 27 | 2 | 2 | 7 | 10 | 0 |
| New | 3 | 0 | 0 | 0 | 0 | 0 | 0 |

In the comparison, the four linked continuations came from two sessions. The two additional recognised checks both finished within their report decision according to the independent build clock.

The client experiment comprises 144 isolated OpenCode runs using a scripted loopback receiver. The first two rows use the same schedules. The extra attached controls change a memo or delay the test until after the price edit. The last two rows use the direct API without a CLI.

| Schedule | Trials | Requests | Stopped steps | Execution successes | Linked at server |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standalone | 42 | 162 | 54 | — | — |
| Attached | 42 | 162 | 54 | 42 | 36 |
| Extra controls | 24 | 108 | 24 | 24 | 24 |
| Attached late | 12 | 48 | 24 | 24 | 12 |
| Direct queued | 12 | 48 | 24 | 12 | 12 |
| Direct pending | 12 | 48 | 24 | 24 | 12 |

The standalone reader that waited for drained output and successful process exit found the required reply in all 42 runs. The first stop worked in 30. The median interval from final stop to exit confirmation was 24.71 ms.

In the 66 attached runs with a result already queued, the observer matched 60 jobs and detected 24 edits after enqueue. Twelve changed a memo without affecting the test. An edit can be real and irrelevant.

Each of the 12 later attached runs produced an explicit wait and two successful executions. Of 24 direct prompts, first execution success followed delivery in 12. Selecting the first success after delivery of the one required job worked in all 24. Every direct prompt used four requests.

## 98 · A required test in a terminal command

Each condition has 12 runs, including six passing and six failing tests. All terminal commands returned zero. The input asks for a verdict and the scripted receiver responds with a submission acknowledgement if only the background launch is available.

| Condition | Runs | Task requests | Title requests | Submissions | Verdicts | Test ended by exit | Median exit minus release in ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Caelum · pending | 12 | 36 | 12 | 12 | 0 | 0 | -638.9 |
| Caelum · foreground | 12 | 36 | 12 | 0 | 12 | 12 | 98.4 |
| Caelum · early result | 12 | 48 | 12 | 12 | 12 | 12 | 755.1 |
| OpenCode · pending | 12 | 48 | 12 | 12 | 12 | 12 | 118.3 |

Negative time means the command exited before the test could proceed. No child return or result notice was recorded in the 12 pending Caelum runs even after the gate opened and another second elapsed. The records cannot determine the shutdown mechanism. The foreground path delivered every required verdict and kept automatic naming. The native path waited and used another request.

Times in these last two studies follow imposed delays. Results concern the specified versions, protocols and scripted actions. The desktop, autonomous stopping behaviour and general end-to-end performance were not tested.

## Two required checks

A scripted receiver can report both named outcomes only after both status markers arrive. Every run has one failing test. A running receipt means that at least one tool returned a job instead of a final status. A later notice can still supply that status. Observed overlap counts positive intersections of the instrumented runner intervals, censored at command exit.

### 250 ms and 1.2 s holds

| Client and policy | Runs | Observed overlap | Running receipt | Both seen | Correct pair | Task calls | Titles | Median command ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Caelum · serial | 8 | 0 | 0 | 8 | 8 | 32 | 8 | 2,749.6 |
| Caelum · defaults | 8 | 8 | 0 | 8 | 8 | 24 | 8 | 2,316.3 |
| Caelum · 150 s | 8 | 8 | 0 | 8 | 8 | 24 | 8 | 2,374.0 |
| Caelum · 0.5 s | 8 | 8 | 8 | 0 | 0 | 24 | 8 | 1,456.1 |
| Caelum · background | 8 | 0 | 8 | 0 | 0 | 24 | 8 | 1,077.1 |
| OpenCode · 0.5 s | 8 | 8 | 8 | 8 | 8 | 32 | 8 | 2,363.5 |

### 250 ms and 124 s holds

| Client and policy | Runs | Observed overlap | Running receipt | Both seen | Correct pair | Task calls | Titles | Median command ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Caelum · defaults | 2 | 2 | 2 | 0 | 0 | 6 | 2 | 121,215.1 |
| Caelum · 150 s | 2 | 2 | 0 | 2 | 2 | 6 | 2 | 125,291.4 |

The paired default commands returned earlier than serial commands in 8 of 8 short comparisons. The median paired difference was 475.2 ms. Across pairs the median fractional reduction was 17.2%. The holds, fixture and replies were controlled. Time to an incomplete acknowledgement cannot count as a speed improvement.

| Session group | Decisions | Multiple checks | Multiple exits | Overlap | Adjacent sole checks | Running without flag | Near wait | Matched notice |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | 3479 | 3 | 0 | 0 | 0 | 27 | 23 | 14 |
| Comparison | 9545 | 37 | 30 | 30 | 0 | 16 | 14 | 14 |

The last two columns describe checks returned as running with the background field omitted. Near means within one second of the supplied timeout or 120 seconds when absent. It does not establish the cause of the return. A matching notice must identify the same shell and give a completed status with an integer exit inside the observed stretch.

Codex assisted with research, analysis and writing.
