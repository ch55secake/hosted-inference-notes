# What does the next model actually need?

25 December 2026 · follow-up to working paper 03

**I would test carrying the full history on a downshift. I would not build a general model switcher yet.** In a public repair experiment, handing a lower-scoring model the earlier work log helped it finish genuinely unfinished work. The cost advantage over a simpler policy is much less certain. The distinction matters: deciding *what to send after an interruption* is easier than deciding *whether to interrupt*.

[Paired analysis](analyse.py) · [Aggregates](results.json) · [Extraction](extract.py) · [Work limits](frontier.json) · [Separate cache sensitivity](increment.json)

## 1. Can it repair anything the first model hasn't already repaired?

KC and Budathoki ran the [Handoff Debt experiments](https://aclanthology.org/2026.emnlp-main.738/). I reanalysed the [4 October data export](https://huggingface.co/datasets/kc-academy/handoff-debt/tree/79244eedc9d58349da0fcf1a2e05916e0ac5af00). Its authors note that some reruns differ from the manuscript. The original study already distinguishes preservation from completion. This analysis crosses the senders and receivers, restricts them to common issues and stages, adds a repeat control and reconstructs the cost of both halves of the job.

The export covers 75 selected SWE-bench Verified issues from 11 repositories. The three locally served models solved 39 (Qwen3.6-27B), 31 (Gemma 4 31B) and 25 (Devstral Small 2 24B) in their initial runs. That order holds when each repository is left out in turn. It is a ranking on this sample, **not a price ranking**.

I paired four first-attempt continuations at the same saved checkout and with the same receiving model. `raw_trace` is a rendered text history; `repo_only` supplies the task and modified workspace; the other two supply prose or structured notes. All four include the original task. Every successor is told to treat the history as fallible. The archive contains 510 interruption points × 3 receivers × 4 views = 6,120 primary continuations. The other 320 continuations are repeats on a selected subset. There were no new model calls in this analysis.

For the direction comparison the same issue and interruption type must exist for **all three** starting models. Their actual edits differ. This leaves 70 first-edit, 57 first-validation and 6 post-failure-edit issue/stage pairs. Each contributes three downward, three upward and three same-model comparisons. There are only 70 distinct issues across those 133 pairs.

| Receiver relative to sender | Paired cases per view | Checkout | Summary | Structured | Full log | Full only / checkout only |
|---|---:|---:|---:|---:|---:|---:|
| Lower scoring | 399 | 136 | 163 | 176 | **194** | 67 / 9 |
| Higher scoring | 399 | 170 | **181** | 173 | 173 | 28 / 25 |
| Same | 399 | 163 | 172 | 166 | 172 | 29 / 20 |
| Lower, all three edits unresolved | 228 | 19 | 27 | 39 | **52** | 39 / 6 |
| Higher, all three edits unresolved | 228 | 41 | **47** | 42 | 40 | 17 / 18 |

The last two rows are a diagnostic subset of 76 issue/stage pairs (44 issues) on which none of the three starting patches passed the official tests. **The 33 net extra passes on downshifts therefore cannot be explained by protecting already-correct work.** The improvement over structured notes is 13 passes, +5.70 percentage points (95% task-cluster bootstrap +1.27 to +11.12). None of the historical task labels is available for online routing.

Across all matched downshifts the log improves on checkout by 14.54 points (95% task interval +8.52 to +20.90; repository interval +5.63 to +24.13). The paired improvement going up is 0.75 points (−3.51 to +5.42). Excluding pairs missing a validation gives +14.36 points going down. Requiring the two validation fields to be present and agree leaves 373 pairs and +14.75 points.

**A challenge to the direction story.** A weak model always receives more downshifts. Perhaps the difference is simply that this receiver needs help. Let `d(A,B)` be the extra pass rate from the log versus checkout when A hands off to B. Compare the mean of `Q→G, G→D, D→Q` with `G→Q, D→G, Q→D`. Each side uses each sender and receiver exactly once, so any additive sender and receiver effects cancel. The difference is only +3.76 points (−0.97 to +8.72). The practical, directional comparison is real in the archive; an extra effect specific to the pairing remains uncertain.

### What if the receiver gets a clean checkout?

Use the 70 common **first edits**, one per sender per issue. Contrast continuing with throwing out both the earlier conversation and the edits. I use the archived standalone run of the same receiver on that issue as a clean start; this reuses runs. It is not an independently sampled new attempt. As in [The Handoff Tax](https://arxiv.org/abs/2608.24358), a restart is a real competitor when switching upward.

| Direction | Log | Checkout | Summary | Structured | Clean start | Log vs. clean, task interval (points) |
|---|---:|---:|---:|---:|---:|---:|
| Down | 99 | 68 | 81 | 85 | 78 | +10.00 [+1.43, +18.57] |
| Up | 86 | 88 | 95 | 93 | 104 | −8.57 [−14.76, −2.38] |
| Same | 91 | 87 | 92 | 84 | 91 | 0.00 [−3.81, +3.81] |

Each row has 210 opportunities per view. Four upward raw runs had execution errors; even four additional passes leave the raw count below the clean count. The clean runs also determined the model ranking. Leaving a repository out preserves that ranking but does not create an independent replication.

### What if the bottleneck is decoding, independently of the price list?

For each lower-ranked receiver, count a success only if the run **finished and passed** within a given number of calls and generated tokens. The table shows a descriptive example, 32 calls and 8,192 generated tokens. The limits apply to the receiver only. A longer run earns zero credit even if it might have had a good patch earlier. This is a time-to-completed-answer measure, not a simulation of how an agent told to finish in 32 calls would adapt.

| First edit, downshifts only | First ≥1k input (M) | All input (M) | Output (M) | Calls | Passes within both limits | Receiver USD |
|---|---:|---:|---:|---:|---:|---:|
| Log | 8.91 | 430.78 | 1.64 | 7,467 | **65** | 185.63 |
| Checkout | 3.84 | 701.82 | 3.06 | 14,316 | 22 | 277.14 |
| Summary | 3.97 | 460.62 | 2.20 | 10,713 | 33 | 193.60 |
| Structured | 3.96 | 485.14 | 2.26 | 11,094 | 33 | 200.79 |
| Clean start | 3.87 | 631.25 | 2.85 | 13,597 | 24 | 252.04 |

All 210 have complete ledgers in every arm. Costs count the **entire** receiver runs including misses and overtime, using the lower tariff in §3, not just work up to the limits. Charging each earlier prefix separately at the higher tariff would add $198.88 to each arm. The first substantial prompt is the first input with at least 1,024 tokens, bypassing a small initial call. The extra 32 on-time passes over structured notes include 34 wins and two losses (+15.24 points; task interval +10.00 to +20.48). Restricting to 44 common first edits per sender where **all three** patches are unresolved, the corresponding counts are 16 versus 8 out of 132, with 9 wins and 1 loss. The full receiver cost difference against structured notes is much less clear: the task interval for log minus structured is −$0.168 to +$0.026 per continuation.

**A check over every pair of limits.** For each of the three downshifts separately, give each successful control run one distinct successful log run with no more generated tokens and no more calls. [A matching exists](frontier.py) for every control at first edit. Any set of limits that admits a particular control success must admit its assigned log success too. So the log delivers at least as many observed successes at **every** pair of receiver limits, even if the limits differ by model pair. The program also checks the counts directly at every control breakpoint. This is a distributional comparison: the matches can cross issues. On the *same* 79 first-edit continuations where both log and structured records pass, the log uses no more of either resource in 61, and the notes do in nine.

This property need not survive other constraints. Include the first-to-last input burden and two Qwen → Gemma structured successes cannot be matched. Include the three price scenarios and eight cannot. In the stricter all-unresolved first-edit subset even the two-resource matching leaves one structured success unmatched. These are failures of the matching certificate, not a count of issues any single budget loses. This finite-sample ordering is not a population guarantee or a substitute for pricing the sender. The protocol was developed on these data.

## 2. Is it worth waiting for a test result?

For 205 predecessor runs the archive has both a first edit and a later first detected validation result. On **89** of those transitions the Git head, diff and short status agreed, the predecessor spent just one extra model call and exactly three intervening step increments elapsed. The log grows with the extra events. The checkout-only prompt is byte-identical before and after. Git equality still cannot rule out changes to untracked contents, environment or running processes.

| Same recorded Git state, one extra model call | Earlier | Later | Later only / earlier only |
|---|---:|---:|---:|
| Full log | 131 / 267 | 135 / 267 | 15 / 11 |
| Checkout, same rendered prompt | 113 / 267 | 114 / 267 | 14 / 13 |

Subtract the checkout repeat: `(4 − 1)/267 = +1.12` points (95% task interval −4.26 to +6.03, 55 issues). Among downshifts alone the estimate is −2.44 (−13.58 to +9.09). There is no clear reason here to pay the sender for another step just to acquire that result. The first detected validation is a terminal heuristic, sometimes a reproduction or build, not the hidden grader. Waiting can still matter if the patch changes.

## 3. Would I pay for a switch?

Start Qwen on **all 75 issues**. At the first observed non-test source edit, give Gemma the checkout and the earlier log. All 75 reach this boundary. The log preserves 22 of the 23 edits already passing and resolves 16 of the 52 that were not. Against uninterrupted Qwen it gains five issues and loses six. Two of the 38 passes were missed by both uninterrupted runs. A fresh Qwen receiving its own log also solves 38. These are realized continuations from the actual checkpoint, not an assumption that actions after a model change stay fixed.

I mapped the recorded per-call usage onto two hypothetical tariffs shaped like five-minute [Claude rates](https://platform.claude.com/docs/en/about-claude/pricing). Expensive write/read/output: $10/$0.20/$40 per million; cheaper: $5/$0.20/$20. They are illustrative **notional prices for different models' workloads**, neither measured invoices nor Claude pass rates. I charge the expensive prefix, a separately cold successor, compaction calls and all downstream work, including unsuccessful attempts. The default scenario assumes each nondecreasing prompt can reuse the previous input if it reached 1,024 tokens. A shorter prompt starts cold. No cross-run cache hits. No charge for generating notes, final verification or orchestration in this table; this favours the note controls.

| Policy | Passes | Calls incl. compaction | Model USD | USD / pass |
|---|---:|---:|---:|---:|
| Gemma alone | 31 | 1,960 | 43.76 | **1.41** |
| Qwen alone | 39 | 4,491 | 166.26 | 4.26 |
| Qwen → Gemma, checkout | 28 | 4,214 | 134.73 | 4.81 |
| Qwen → Gemma, summary | 33 | 3,453 | 116.12 | 3.52 |
| Qwen → Gemma, structured | 33 | 3,724 | 120.58 | 3.65 |
| Qwen → Gemma, full log | **38** | **3,021** | **120.99** | **3.18** |
| Qwen → Devstral, full log, same lower tariff | 37 | 5,542 | 167.24 | 4.52 |
| Gemma, clean Qwen restart on nonzero or missing first validation | 37 | 4,046 | 126.34 | 3.41 |

The larger prompt is not the dominant cost. Across 75 tasks the first substantial Gemma input grows from 1.44M to 3.48M tokens when the raw log is passed. Yet total Gemma input falls from 83.59M to 41.69M. It generates 241,532 tokens instead of 557,758. The sender already cost $88.24 in either case. Raw history beats a free summary on cost per pass, but costs $4.87 more in total. The outcome contrast with the summary is 7 wins and 2 losses (−1.33 to +14.67 points). The archive has one inconsistent checkout-only label in this table: the secondary field would give 29 rather than 28.

The restart tactic runs Gemma through its first detected validation. On 16 nonzero exits it stops there. On 17 missing results it has already paid for the complete attempt. In either case it discards the edits and buys a clean Qwen attempt. These restarts use the archived independent runs on the original issue. It makes 33 restarts and wins seven but loses one against Gemma alone. The log policy beats this control by one pass, **nine wins and eight losses**. Estimated local execution plus validation totals 148,928 seconds for the log path versus 152,899 for Qwen, 128,284 for Gemma and 188,627 for the restart rule; these are sums using the sender's event timestamps, not hosted latency predictions.

**The baseline that changes the interpretation:** randomly assign whole issues to Qwen with probability `(38−31)/(39−31) = 87.5%`, otherwise Gemma. This matches 38 passes in expectation on the observed distribution for $150.95. Switching saves **19.85%** at that point. But a random mixture of the restart rule and Qwen matches 38 for $146.30, reducing the saving to **17.30%**. At $120.99, whole-model random assignment alone expects 36.04 passes. The handoff's estimated advantage is +2.61 points (task interval **−4.47 to +9.91**; repository interval −5.87 to +11.73). The 38-pass target is set after seeing the results. These comparisons locate an opportunity, not a demonstrated saving at equivalent quality.

| Pricing sensitivity | Full log | Whole-model mix at 38 | Saving |
|---|---:|---:|---:|
| Optimistic reuse | $120.99 | $150.95 | 19.85% |
| Plus $0.25 per final check and $0.05 per switch | $143.49 | $169.70 | 15.44% |
| 5% of eligible tokens miss | $161.32 | $227.67 | 29.14% |
| Uncached at $8 and $4 input | $748.68 | $1,358.87 | 44.91% |
| Same expensive rates on both | $146.22 | $154.63 | 5.44% |

**What would beat it?** A perfect check after Gemma would launch Qwen 44 times for 45 total passes, using the held-out tests as an unattainable routing oracle. More realistically suppose the check flags a fraction `r` of failures and `f` of successes, independently of Qwen's outcome and price within each stratum. Always replace a flagged patch. The new expected pass count is `31 + 14r − 6f`. At `f = 0.10` the check needs `r = 0.543` for 38 passes. Expected model spend is then $110.94, leaving **13.4 cents per issue** for the check and extra handling before reaching $120.99. At `f = 0.20` the allowance disappears. Detection of the 14 *fixable* failures and the 6 *fragile* passes matters more than detection of failures in general.

### The receiver's advantage shrinks when the clock starts at the beginning

The [all-starts calculation](budgets.py) now counts **both** models' generated tokens, including compaction, per issue. Count only passing runs completed within the indicated allowance. The last column uses unavailable hidden tests to decide whether to restart and is a diagnostic, not a deployable policy.

| Generated-token allowance | Qwen | Gemma | Qwen → Gemma, log | Restart on bad/missing validation | Restart with perfect verifier |
|---:|---:|---:|---:|---:|---:|
| 8,192 | 9 | 27 | 19 | 21 | 27 |
| 16,384 | 28 | 31 | 36 | 25 | 34 |
| 32,768 | 35 | 31 | 37 | 35 | 41 |
| No limit | 39 | 31 | 38 | 37 | 45 |

I checked every point where one of the first three curves changes. Even choosing the limit in hindsight, the log policy never beat the better standalone model by more than **five of 75**. The same ceiling held, separately, for a call limit and a limit on the optimistic model spend. It is not a bound on joint constraints or on future adaptive strategies. The [recorded curves](budgets.json) include an exploratory simultaneous uncertainty calculation: for each paired resample, take the largest absolute departure from the observed log-minus-direct difference across both direct models, all three axes and every cutoff. Its 95th percentile is 16.00 percentage points by task or 16.70 by repository, much larger than 5/75. No cap yields convincing evidence for introducing a switch on this sample. A good continuation choice at a forced interruption is a different decision.

## 4. What translates to hosted APIs?

- [Ganz et al., The Handoff Tax](https://arxiv.org/abs/2608.24358), 25 August, already found that full history helps downshifts relative to discarding the trajectory on commercial models. For a useful cost control, interpolate their Table 1 standalone means at the reported downshift quality. Claude Opus 4.7 → Haiku 4.5, 65.6%: $0.51 versus about $0.638 for the lottery. GPT-5.6 Sol → Luna, 81%: $0.41 versus $0.379. Table 6 lists $0.42 for that GPT aggregate; either way the lottery is cheaper. These are comparisons of rounded means across switched subsets, not new paired estimates or preserved-thinking tests.
- [AgentBaton](https://arxiv.org/abs/2610.35959), 25 October, also studies costed downshifts. It learns a detector; copying it would violate the no-decision-model constraint. Its fixed-turn controls matter. [RouteMatrix](https://arxiv.org/abs/2612.09311), 6 December, makes the case for comparing against direct assignment. [State in Plain Words](https://arxiv.org/abs/2612.40097), 24 December, shows why a note can change an interpretation even while preserving the topic. It is not a replication of the repair experiment.
- [Ye et al., SoL-Pi v2](https://nvlabs.github.io/SoL-Pi/v2/), 17 December, already ships model switching in Pi, Claude Code and Codex. Its [Claude Code proxy](https://github.com/NVlabs/SoL-Pi/tree/6d1fa64efc52121f7ee48ca6946a12ad15b36ab8/src/model-switch/claude-code) uses handoff and return judges, a brief plus recent work on the way down, and a hand-back note on return. Its authors report that on 51 EdgeBench tasks, Claude Code with switching averaged 58.8 at $16.72 per task, compared with 63.2 at $23.21 without. Their 39-task Pi ablation loses 6.6 points when the handoff judge is removed. A fixed switch cannot inherit the judge-based system's results. The separate fixed-time case study is also a reminder that cost savings are not speedups.
- [pi-model-switch](https://github.com/nicobailon/pi-model-switch/tree/b254ece4fe90d34938fdd69c975379041dce9c53) already warns when a switch would reprice a warm prefix. [cc-cache-expiry-handoff](https://github.com/ossianravn/cc-cache-expiry-handoff/tree/0ea2edea4fdc20976f15750c3bd066f4db266beb) and [Cachetoast](https://github.com/rhunterharris/cachetoast/tree/8e19483bcdca5e0e743fe9e18adf8cc4f3412f4c) can keep a session warm or prepare for its next start. These features alone do not justify a new orchestrator.

The narrower experiment is possible because [Opus 5.6 can use Fable 5.2 blocks](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking#which-model-switches-keep-reasoning), in the eligible account, but the reverse direction loses Opus thinking. **A text log is not preserved thinking.** The decisive comparison is Opus with the same visible history, tools and checkout, with and without the eligible prior blocks, after a *completed* assistant turn. A tool-result request is not a fresh turn: [the current turn's blocks are mandatory](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/blocks). Use separate branches, count returned usage and transformations, and keep each history append-only. Validate that the full arm actually retained its blocks. Give the no-thinking branch the same adaptive setting for future work. Repeat full-history continuations to estimate sampling noise; include Fable throughout, Opus throughout, an ordinary summary, and the simple restart rule. Score all starts with hidden tests and price rejected calls, recovery and build time.

### What would the extra input cost?

Separate private **size-only** replay, same 20,121 Astra requests as paper 03, no Claude calls. Switch at the first cold *new-user* marker in a segment after up to three refreshes at 270-second intervals. Of 107 holdout segments, 21 qualify and 18 have positive prior reasoning counts. A user marker is a proxy, not proof of a valid Claude turn boundary. Add a hypothetical packet equal to the number of previous reasoning tokens in that segment (29,134 across those switches). This prices an increment over the recorded lengths; it does not assert that a provider omits or preserves those tokens, or that its token count would match.

The first write costs $0.146. Keeping that packet through later requests, rewrites and refreshes including abandoned pings costs **$0.392** in total. Retaining just the preceding completed turn from the start costs $0.268. Discarding the inherited packet at the next cold user boundary instead costs $0.321. But dropping it at the very next user turn, even on a hot prefix, costs **$5.40** including lost reads. Ten hot drops drive the difference. [Changing the prefix](https://platform.claude.com/docs/en/build-with-claude/prompt-caching#caching-with-thinking-blocks) costs more here than continuing to read the extra tokens. The calculation assumes the prefix up to the first reasoning-producing request stays reusable.

At a switch, let `C(j)` be the future input cost of a token first written on request `j`, including later refreshes. For `T` extra tokens the cost is `T C(j)`. If a saved output token at that switch would itself have entered every subsequent prompt, its avoided cost is `20 + C(j+1)` in the same per-million units. The median break-even is **489 avoided output tokens** per positive switch, with fixed later work. If those outputs never re-enter input, the aggregate break-even is 19,590 output tokens. This is not evidence they are saved. Do not use a drop as a cheap way of probing utility while the prefix is hot.

## Reproduction

```sh
data=$(mktemp -d)
uv run --no-project extract.py "$data"
uv run --no-project analyse.py "$data"
uv run --no-project frontier.py "$data"
uv run --no-project budgets.py "$data"
```

The extractor verifies a pinned manifest and 338 public Parquet files (~1.22 GB). It discards text, revision identifiers and response IDs from its numerical ledger. Downloaded inputs stay in the chosen directory. `analyse.py`, `frontier.py` and `budgets.py` write only aggregates to the matching JSON files. Use `--cached` on the extractor only after validating the files. The separate `python3 increment.py <private-size-trace.json>` sensitivity requires the paper 03 workload; `increment.json` contains the aggregate results. No private trace is supplied.

- Success requires `validation_passed == true`. Of 6,120 main runs, 38 had an execution error and four had contradictory pass fields. The official secondary field is sometimes missing. The costed table has a complete event ledger on every path. The full export has 6,623 ledgers; two differ from their run totals and neither enters the costed paths. The `extract.py` join checks all 510 interruption labels against predecessor validation timings and finds no gap between the last recorded response at the cut and the next matched call.
- The [source harness](https://github.com/anjilab/agent-handoff-debt/tree/7ae51d0b8e9d0d85c4326dc7eab4bcd9de560e78/src/handoff_debt) freezes repository state and renders the history. Its checkpoint detection, validation and precomputation work is not billed as deployed inference. We include one final check per selected job in the paid scenario, two for oracle retries. Exact parallelism, tool charges, hidden provider work and real cache hits remain unknown.
- Percentile intervals use 10,000 resamples, seed 261225, keeping all observations of a source task together. Repository intervals resample the 11 repositories where available. In the equal-spend calculation the interpolation is recomputed per draw where feasible. Estimates are exploratory, with multiple comparisons, small clusters and no independent policy-selection split. Results are not equivalent to repeated runs on new tasks.
- The [upstream mixed-source licence](https://huggingface.co/datasets/kc-academy/handoff-debt/blob/79244eedc9d58349da0fcf1a2e05916e0ac5af00/LICENSE) and [upstream notices](https://huggingface.co/datasets/kc-academy/handoff-debt/blob/79244eedc9d58349da0fcf1a2e05916e0ac5af00/THIRD_PARTY_NOTICES.md) apply to the public data. None of its trajectories, prompts or patches is bundled here.
