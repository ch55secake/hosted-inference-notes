# Canopy, round two · 25 December 2026

**Keep Canopy as a small scheduling feature.** At equal expected inference spend, richer grouping saved **5.1% mean / 9.1% median** in a long-answer simulation on 30 external PRs. The typical *paired* PR gained nothing. A short-answer control that simply skipped cache warmup was just as fast. Neither crossed the previous 20% median bar; no split response was graded live. [Compact results](summary.json).

The stronger result is about **when to release the next request**. For Claude, one real, streaming worker can warm its peers. Replaying three independent reviews, waiting for the first stream event rather than staggering launches by eight seconds cut simulated median time to *all three answers* from **24.83 to 11.89 s**. Time to the first review covering every core issue barely moved. This is a small integration change with a useful but narrow payoff.

## What was measured

[IronBee’s 20 October release](https://github.com/ironbee-ai/code-review-benchmarks/tree/d7300e86b568dad527f501f50510ab5bdbff3bb5) ran independent, one-prompt, whole-PR reviews of [Martian’s benchmark](https://arxiv.org/abs/2611.26942). I rebuilt file lengths from the 50 public benchmark forks and joined the usage, latency, file-attributed finding lengths and judge votes for **1,350 reviews**: 673 changed files, 158 core issues, five projects, three hosted models, three effort levels and three repeats. GPT and Claude ran on Bedrock; Gemini through OpenRouter. No new model calls. [Data](reviews.jsonl) · [Measurements](measured.json) · [Original methodology](https://github.com/ironbee-ai/code-review-benchmarks/blob/d7300e86b568dad527f501f50510ab5bdbff3bb5/docs/METHODOLOGY.md).

| Measured, 150 reviews/row | Output ÷ files¹ | Median seconds | All core found | Also no panel false positives |
|---|---:|---:|---:|---:|
| GPT-6.1 Sol low | 29 | 6.91 | 18 | 7 |
| GPT-6.1 Sol xhigh | 525 | 104.60 | 27 | 8 |
| Claude Sonnet 5.5 low | 73 | 8.89 | 58 | 5 |
| Claude Sonnet 5.5 xhigh | 591 | 54.48 | 70 | 2 |
| Gemini 4 Argon low | 61 | 14.41 | 34 | 3 |
| Gemini 4 Argon high | 995 | 132.01 | 46 | 12 |

¹ Total generated tokens, including reasoning, divided by total files across the runs. Never observed per-file decoding. **512 was plausible as a mean at high effort.** Sol xhigh’s *per-review* output/file ratio ranged from 235 at p10 to 2,077 at p90; **91.6% of its output was reasoning**, with no file labels. The published judge panels include other model families; they are evaluation metadata only. The goldens are incomplete, so “no panel false positives” is a strict proxy. An oracle that recognized such a complete Sol xhigh review and tried again up to three times would get just 4/50 PRs over that bar, using $21.72 at the study’s uncached list prices and 16,500 summed seconds including failures.

## What was simulated

I gave both arms the same 8 slots, token bucket, exact prefix planner, coalesced prewarms, event-driven dispatch, optional no-cache route, one-answer option and global budget allocator. The **simple** arm tries overlap-first filling at multiple caps plus longest-first balancing across a few candidate group counts. **Canopy** also tries merging the heaviest overlapping pairs and packing by shared bytes under a forecast decode ceiling. All forecasts use only diff lengths and a fixed effort prior. The test slice is Grafana, Keycloak and Sentry (30 PRs, 372 files), separate from Cal.com and Discourse. No parameter was optimized on these projects. Corpus-level statistics were visible during design; this is an external replay, not a blind trial.

| Replay | Expected $ per portfolio | Simple → Canopy, mean s/PR | Median s/PR | Mean saving |
|---|---:|---:|---:|---:|
| Test, Sol xhigh | 4.731 | 94.13 → 89.36 | 91.98 → 83.60 | 5.07% |
| Test, Sol low | 2.834 | 7.92 → 7.84 | 7.62 → 7.58 | 0.96% |
| All 50, xhigh | 8.186 | 100.39 → 95.77 | 94.86 → 89.14 | 4.61% |
| All 50, xhigh, 2 slots | 8.186 | 98.36 → 96.80 | 94.09 → 91.72 | 1.59% |
| All 50, xhigh, each PR separately budgeted | 8.186 | 100.29 → 98.78 | 97.20 → 94.86 | 1.51% |
| Previous 380 changes, first simulation, Astra | 455.246 | 56.74 → 55.14 | 37.85 → 36.75 | 2.81% |
| Same 380 changes, indexed seeds, Astra | 454.531 | 56.39 → 54.46 | 38.46 → 37.11 | 3.41% |

- **20 test PRs tied**, 8 improved, 2 worsened. Three improved at least 20%; the 106-file PR regressed 98.8 → 130.1 s. Test xhigh p95: 196.7 → 188.0 s. A paired PR bootstrap for the mean improvement spans −0.07% to +11.91%; descriptive only, with just three test repos. Low effort with adaptive batching and no source caching already averaged **7.84 s**. [Per-PR comparisons and stresses](replay.json).
- **Quality sensitivity:** if split calls reproduced the original answers exactly, 17/90 test xhigh reviews would cover all core issues, 5/90 also without a panel false positive. Both plans would deliver the same expected **14.94/90 complete by 120 s**, including all five strict ones. About 85% of wall time saved was on incomplete reviews, which already consumed 82% of time. This is not evidence the split answers remain equally good.
- **Hindsight check:** let the allocator see the realized mean time of every schedule across the three repeats and 16 risk scenarios each. Even that choice saved only **16.3% mean** versus the regular test control, **1.58%** versus the equally informed control. This is a ceiling for the tested menus and mean objective with one fixed decision per PR, not for all possible algorithms. [Diagnostics](diagnose.json).
- At 3–25% extra input allowance, full-sample mean savings ranged from 1.89% to 4.61%. Giving both arms one padded prefix containing every multiply used source file reduced the gap to 3.66%, or 1.38% at the larger allowance (median **1.59% slower**). With a slow, unreliable service the gain was 2.55%. On the older corpus the [first draw](initial.json) gave 0.76% at two slots and 3.11% at sixteen. A [second draw](original.json) gave 0.68% and 3.81%. The earlier 10.8% used different controls, lengths and barriers.

### Dollars, timings and assumptions

All 50 fit individually below [Sol’s 272k short-context threshold](https://developers.openai.com/api/docs/models/gpt-6.1-sol). **At exactly the one-call price there is nothing to split** under conserved output: every required block already appears once at the cheapest fresh rate; splitting adds at least header reads. Both planners get one call’s input cost plus 10% *of input* across the portfolio, plus conserved output including expected retries. Thus $4.731 vs $4.731, not vs the cheaper $4.483 one-call plan. Actual simulated ledger averages were $4.7331 vs $4.7330. Price each candidate by input, prewarms, misses, extra outputs and retries; buy the best incremental forecast seconds per dollar along the lower convex envelopes, randomizing at most one marginal PR. No observed output or post-hoc grade goes into this choice. Equal in expectation, not a per-run hard cap.

- Input: each assignment gets its diff + 128 tokens, own numbered post-image when available and up to four changed neighbours by rare identifier overlap. Like IronBee, limit full files to 60k characters individually and 500k in total; use `o200k_base`. Reconstructed source + diff counts differ from Sol’s reported full input by median 1.03% absolute; framing and neighbour policy are constructed. Sol fresh/write/read/output: $2/$2.50/$0.10/$10 per million. A warm 2,048-token header, up to three extra [explicit breakpoints](https://developers.openai.com/api/docs/guides/prompt-caching). Co-write the first child with its parent; independent branches proceed without a global barrier. No cached answers or persistent memory.
- Forecast 512/32 tokens per file at 64 tokens/s for xhigh/low, weighted by √(diff + 64), capped before square root and normalized within PR. For replay allocate visible output by finding characters; split hidden mass half by those characters and half by diff weight. If no finding is located use only diff weight. Varying the hidden fraction attributed to findings from 0 to 90% gives 5.58–3.88% mean gain. Charge 128 extra generated tokens per additional call; 0–512 gives 5.46–2.95%. Changing shard boundaries **could change reasoning, duplicates, recall, repair and verification costs** in either direction.
- Cold service proxy: 1.55 s + 1 s/25k input tokens, cached reads count 10% for time. Allocate remaining observed latency in proportion to output, floored at 1 ms/token (binds for 11/150 low, zero xhigh). Local dispatch/check: 1.25 s + 20 ms/request. 5% shared-read misses charged as rewrites, 1% full paid answer retry, 2% full paid warm retry, one-second backoff, second attempt succeeds. Full-input token bucket initially 1M at 1M/min per isolated PR, not a model of provider internals. Slow stress: 8 s warm, 20% misses, ±25% service jitter, 5/10% retries. No bill for local CPU or human work; no separate model judge assumed at runtime. Reported times sum independent PR spans, not throughput on a common saturated queue. Full menu construction locally took about 1.5 ms median / 74 ms max on the public set, excluded.
- Old-corpus control uses [the existing lengths](../canopy/sizes.json), 16-file/65,536-source caps, Astra prices 4× Sol, 3 s warm and 10.5 s/512 generated. Multiply the diff-weighted 512 forecast by independent mean-one lognormal noise (log σ=1); these are **not** observed lengths. Fixed 16-file uncached grouping sets the budget. The flat-cost check reproduces $447.9575568 before overhead and retries.

## A useful scheduler with no re-prompting

[Claude makes cache entries available when a response starts](https://platform.claude.com/docs/en/build-with-claude/prompt-caching#when-a-cache-entry-is-available). On 48 Sonnet 5.5 low PRs with three clean timings, take each of the six launch orders, use the [first streamed event](https://github.com/ironbee-ai/code-review-benchmarks/blob/d7300e86b568dad527f501f50510ab5bdbff3bb5/crbench/providers/bedrock_anthropic.py#L30-L40) as the readiness proxy and hold observed durations and answers fixed. One missing first-event time and one retry excluded. Simulated prices assume full-prefix hits after that event, none before, no hit latency discount, three available slots. **These launches, cache hits and costs were not observed.**

| Launch policy | $ for 48 triples | Median all done | Core issues returned by 15 s |
|---|---:|---:|---:|
| All simultaneous, no cache | 20.84 | 9.40 s | 77.6% |
| [Eight-second stagger](https://github.com/zbedforrest/pr-review-server/blob/1af7ab5904c61cf1d0bcbcc4452ec43005c5406c/pkg/reviewer/service/review_helpers.go#L173-L205) (0/8/16) | 11.27 | 24.83 s | 65.7% |
| Wait for the first answer to finish | 10.15 | 17.96 s | 66.9% |
| Standalone warm, duration proxied by first event | 10.48 | 12.00 s | 52.0% |
| One useful leader; release both on stream start | 10.15 | 11.89 s | 72.4% |

Only 24/48 had any single answer covering all core issues. Among these, the first such answer arrived at median 9.42 s staggered vs 9.27 s gated. Only 3/48 had any strict answer. **Implement the gate where a fan-out already exists.** Match the full prefix and settings, await `message_start` with cache-write/read usage, release waiters outside the worker semaphore, bound the wait and fail open. For GPT use completed `prompt_cache_options.prewarm`, not a presumed Claude-style signal.

## Closest competition checked

30-day discovery window 25 Nov–25 Dec; competitive scan back to 26 Sep.

- [Loupe v0.49.0](https://github.com/context-labs/loupe/releases/tag/v0.49.0), 23 Dec: the closest installable reviewer. [Feature/test coupling, first-fit decreasing, shard caps](https://github.com/context-labs/loupe/blob/ca87ab6e8f6041d3419244c9817c27b7934bb5a6/packages/core/src/shard.ts#L390-L403) **and** [a coordinated warm when two eligible peers match](https://github.com/context-labs/loupe/blob/ca87ab6e8f6041d3419244c9817c27b7934bb5a6/packages/core/src/prewarm.ts#L311-L327). Opt into [`promptLayout: "shared-prefix"`](https://github.com/context-labs/loupe/blob/ca87ab6e8f6041d3419244c9817c27b7934bb5a6/docs/configuration.md#L65-L67); it uses a short generation warmup, not the exact optimizer here.
- [SWAN-AISQL §§3.4, 4.3.3](https://arxiv.org/html/2612.10198v2), 7/18 Dec: [working provider-aware lifecycle](https://github.com/ZhaoFuheng/SWAN-AISQL/blob/424889bc83610046ad24d12396d80294d3da8c24/src/client/ai_client.cpp#L1765-L1912) parks peers without holding a slot, checks prices and retries failed reuse. For 300 live OpenAI report queries, 43% lower inference cost, 23.38 → 22.99 s. Strong precedent for separating cost savings from latency.
- [Roblox §7.3](https://arxiv.org/html/2612.17494v1#S7.SS3), 9 Dec: production uniform diffs and coordinated warmup, 76→90% exemplar cache share. [PR Review Server](https://github.com/zbedforrest/pr-review-server/blob/1af7ab5904c61cf1d0bcbcc4452ec43005c5406c/config/config.go#L32), 21 Dec, supplies the 8 s comparator. [PORTAL](https://arxiv.org/abs/2612.19499) needs inference-engine support unavailable on ordinary hosted APIs. Source inspection, not a live product comparison.

**Next test worth paying for:** only if an existing reviewer already fans out. Randomize whole PRs between simple adaptive grouping and the extra search under identical request limits, record real cache read/write and reasoning usage, then count *complete, independently adjudicated reviews per deadline and dollar*, with false-positive triage and all recovery calls. The gate is a cheaper experiment first.

## Reproduce offline

From the parent directory, Python 3.11+, standard library. `--old` uses the neighbouring length file. Its random seeds use numeric change indices so the input omits repository and revision identifiers. This reproduces the second draw; the first draw is archived as aggregates only. [Measured data](measured.json) · [Main replay](replay.json) · [Hindsight/quality](diagnose.json) · [Older workload](original.json).

```sh
python3 -B canopy-next/measured.py
python3 -B canopy-next/replay.py
python3 -B canopy-next/diagnose.py
python3 -B canopy-next/replay.py --old
python3 -B canopy-next/summary.py
```

Optional network reconstruction: `uv run --no-project canopy-next/harvest.py` (public URLs only; `--resume` after an interruption). [NOTICE](NOTICE). Each `reviews.jsonl` record stores PR ID, core count, post-image lengths, diff lengths, neighbour IDs, then three rows per profile: `[prompt_tokens, output, reasoning, calls, seconds, first_chunk_seconds, core_ids_found, false_positive_count, uncached_list_usd, [[file_index, finding_chars], ...]]`. `-1` means unplaced, 0.077% of character mass. No source, review text or session data retained.
