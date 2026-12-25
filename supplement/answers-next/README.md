# When does a second coding window earn its keep?

**Paper 07 supplement.** [View-change comparison](paired.json) · [Graph evidence](evidence.json) · [Offline cost model](bill.py) · [Upstream notice](NOTICE)

25 December 2026 · Discovery: 25 Nov–25 Dec · Products: 26 Sep–25 Dec · [Replay](paired.py) · [Aggregates](paired.json)

**A different view sometimes produced the only passing patch. Overlap itself has no demonstrated advantage here.** On 354 repairs with partially overlapping prompts, a retry after failed patch extraction recovered **7** issues. Widening the original view recovered **7** too. Even knowing which patch would pass, buying both overlapping answers cost **2.07×** as much per resolution as the stronger single view.

## New replay: actual hosted responses, not retrieval scores

[Beyond Localization](https://github.com/buaabarty/beyond-localization/tree/1d2eba147b25d167110114b775c2c85e04eebf43) is a **23–25 Dec research artifact**; I could not verify a separate publication. Its [untabulated pruning arm](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/analysis/reproduce.py#L444-L447) pairs with context-size and order experiments. [413 screened SWE-bench Lite/Verified issues](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/tables/text_setup.txt), 12 Python repositories, one response per included condition. [Vendor DeepSeek-V4.1-Flash-1017](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/README.md#L131-L146), 8 Dec UTC, temperature 0, thinking off, 8,192 output cap. The `deepseek-flash` alias [changed 14 Dec](https://api-docs.deepseek.com/updates/).

- **S**: functions edited by the developer plus five others; **W**: the same blocks plus ten more, order can change. **B**: the authors’ BM25 top five drawn from the targets plus 20 others. **Oracle-enriched inputs** throughout: the target locations inform pool construction, not a deployable retriever.
- Matched system, issue and instructions; compared function blocks by path, qualified name and source, ignoring position IDs and trailing newlines. Three nested target pairs occupy one block each. **354** S/B pairs shared 1–4 blocks with unique material on both sides; 55 shared none, four contained all of B. The table uses the 354 only.
- **→** keep the first extracted patch, requesting the second only on empty/rejected output, before tests. **+** buy both and count either passing: hindsight ceiling for choosing one saved answer. These combinations are my replay, not the authors’ running system.

| View | Resolved / 354 | Calls | Model $ | Test seconds¹ |
|---|---:|---:|---:|---:|
| B | 187 | 354 | 0.658 | 3,875 |
| S | 217 | 354 | 0.513 | 4,145 |
| W | 211 | 354 | 0.683 | 4,678 |
| B → S | 220 | 434 | 0.870 | 4,410 |
| S → B | 224 | 392 | 0.662 | 4,268 |
| S → W | 224 | 392 | 0.676 | 4,321 |
| S + B | 240 | 708 | 1.171 | 8,021 |
| S + W | 243 | 708 | 1.196 | 8,823 |

¹ Summed recorded test wall times for nonempty patches; **model latency unavailable**. Recorded usage repriced at [25 Dec off-peak](https://api-docs.deepseek.com/quick_start/pricing) $0.15/M input, $0.60/M output, cold, excluding retrieval, testing and selection. No invoices. With recorded hits at $0.003/M, S → B costs $0.635 vs S → W $0.648.

**Where the second answer helped.** Of S’s failures, B rescued **23/102** where B also showed every target block, **0/35** where it missed one or more. In the reverse direction, S alone resolved 36 additional cases in that incomplete stratum; **29** were cases where B already showed *every target file* but omitted function bodies. This is retrospective; target visibility tracks issue difficulty and [shown files bound editable paths](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/rerun/extract.py#L95-L108).

**Selection matters.** Only seven of those 23 B-only wins followed an empty S patch; 15 had two tested patches and neither generation hit the cap. Among the 38 empty S patches, B and W rescued four in common and three each uniquely. Widening minus changing view: **0.00 pp** (descriptive 95% interval −2.33 to +0.85); with perfect selection, **+0.85 pp** (11 gains, 8 losses; −2.61 to +2.98). Paired percentile bootstrap, 10,000 draws of whole repositories, issue-weighted; only 12 clusters. Across all 413, both fallbacks scored 257 vs S’s 250.

**Same evidence control.** On 377 issues with fresh replies to both orders, moving the same target blocks from first to last among 20 other functions yielded 27 first-only and 15 last-only passes. Even here, retrying on empty gave **226 → 233**. Excluded 36 cases reusing a prior answer. No same-order repeats, randomized overlap or merged answers: complementary passes alone cannot establish a benefit from new evidence.

## A separate 411-task experiment: which prompt goes first?

The same release includes [Agentless runs](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/tables/tab-evidence-transfer.tex) with developer edit locations supplied. In this archive `O` denotes the original prompt, `G` the graph packet, `F` filler and `W` another issue's packet. A `>` means retry only when no patch was extracted. The second request is an independent saved answer to the original task; it does not see the failed response.

| Policy | Calls | Tested | Passes | Estimated model USD |
| --- | ---: | ---: | ---: | ---: |
| O | 411 | 355 | 227 | 0.596 |
| O → G | 467 | 386 | 245 | 0.882 |
| G | 411 | 359 | 253 | 1.469 |
| G → O | 463 | 386 | 262 | 1.629 |

The same 25 tasks yield no patch in either order. On 328 tasks both prompts yield a patch, and ordering decides which one is kept. Among those, the graph edit alone passes 37 and the original alone 20. Of the 56 empty original edits, G rescues 18, F rescues 14 and W rescues 11. The G versus F difference on this subset is uncertain: nine gains, five losses, paired repository-bootstrap interval −5.56 to +13.51 percentage points. The controls change the text; none repeats an identical request.

For one graph call per task the paired change versus the original is 55 gains and 29 losses. Its estimated model cost per passing repair is 2.21 times the original. With free verification and graph preparation, the cheapest of the four policies changes from O to O → G at 0.735 cents of common work per task, then to G → O at 2.404 cents. These are modelled break-even points, not measured operating costs.

From `supplement/`, `uv run --no-project answers-next/evidence.py` fetches the pinned archive (~61 MB), validates its digest and checks prompts, patch hashes, test reports and released labels. One filler test timed out. Costs use the archived text, the [public tokenizer](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash/blob/60d8d70770c6776ff598c94bb586a859a38244f1/tokenizer.json) and a second encoding (`o200k_base`). This archive lacks exact API usage. `python3 -B answers-next/bill.py` works offline from the saved aggregates. [Source](evidence.py).

## Recent external checks

- **[PolyAct, 16 Dec](https://doi.org/10.5281/zenodo.25286266)**, Table 1 and Appendix C: seven grouped SWE-Atlas QnA sessions, GPT-6.1 Sol. Shared-log workers vs single: **34 vs 13** of 66 at 60k, **35 vs 33** at 272k (3.13× cost, 0.55× time). The larger single window avoided compaction. Whole-system comparison, one run; [public metrics omit answers](https://huggingface.co/datasets/ringlochid/polyact-run-metrics/blob/49c5af08ddd87af4abd72347ff683cc9754c1b9e/README.md#scope-and-reuse). Paper CC BY 4.0, metrics evaluation-only.
- **[RAVEN, 21 Dec, Table 7](https://arxiv.org/html/2612.34761v1#S5.SS2)**: isolated review routes vs joint reasoning improved semantic F1 **16.22 → 22.16** on DeepSeek-V4-Flash, emitting 192 → 255 comments. [Bundles](https://arxiv.org/html/2612.34761v1#S3.SS3) change specialization and work, not just overlap.
- **[TreeRA, 23 Dec](https://arxiv.org/html/2612.38524v1#S3.SS2)** propagates parent tool results into focused child searches. [Table III](https://arxiv.org/html/2612.38524v1#S4.SS3): full vs tree-free **117 vs 113/150**, 1.95M vs 1.90M tokens. [Full vs no retrieval](https://arxiv.org/html/2612.38524v1#S4.SS5) took 1,117 vs 275 s on 499; the headline uses a leaner variant. Neither anonymous replication site was accessible here.
- **[Single-pass bug fixing, 14 Dec, Tables VIII–IX](https://arxiv.org/pdf/2612.21797v1)**: Qwen3.6 resolved 46/245 with every edited line visible vs 6/255 otherwise at 32k; 16k → 128k yielded 52 → 54/500. Observational. **[Mega-Prompt, 5 Dec](https://arxiv.org/html/2612.08599v1#S5.SS1)**: 71/72 single-reply diffs failed to apply; [Appendix A](https://arxiv.org/html/2612.08599v1#A1.SS2) specifies small seeded tasks. Hold the editor fixed. These arXiv v1 papers use the [nonexclusive distribution license](https://arxiv.org/licenses/nonexclusive-distrib/1.0/).

## Baselines and decisive test

**Run [OpticDiff v0.30.0, 12 Dec](https://github.com/OpticDiff/code-reviewer/releases/tag/v0.30.0)** with `--chunk-strategy split`, then `--no-context` as ablation. [Disjoint diffs](https://github.com/OpticDiff/code-reviewer/blob/8e8884ee0e60dfb03254b1988bec5c6c484eaf30/internal/diff/chunker.go#L49-L100) share a [changed-file list and related unchanged usages](https://github.com/OpticDiff/code-reviewer/blob/8e8884ee0e60dfb03254b1988bec5c6c484eaf30/internal/reviewer/reviewer.go#L390-L475). [Loupe v0.49.0, 23 Dec](https://github.com/context-labs/loupe/releases/tag/v0.49.0) couples [exports and call sites](https://github.com/context-labs/loupe/blob/dc58b808998d1c31d284f9657d2a21066126bc0d/packages/core/src/shard.ts#L390-L403) and [lists other shards’ exports](https://github.com/context-labs/loupe/blob/dc58b808998d1c31d284f9657d2a21066126bc0d/packages/core/src/shard.ts#L939-L962). Both Apache-2.0. Literal overlap exists in [CodeSage, 24 Dec](https://github.com/jaisandeep842/CodeSage-AI/blob/ff6d870136e83b26b3eff8ca133b0f8ff033bd89/backend/app/services/reviewer.py#L240-L281): [300 lines, up to 20 repeated](https://github.com/jaisandeep842/CodeSage-AI/blob/ff6d870136e83b26b3eff8ca133b0f8ff033bd89/backend/app/services/reviewer.py#L27-L75); source only, no license found.

**Isolate co-visibility:** balance four groups A–D without gold. Compare `AB CD` repeated three times with `AB CD AC BD AD BC`. Same six calls, same files, three exposures each. Share the first two replies, counterbalance order, fix output caps, editor and blind selection. Prelabel held-out dependencies split vs already together in AB/CD; test the paired difference in these gains. Also beat one ranked prompt and an empty-patch retry on hidden passes per dollar and p95 latency, charging cache, retries and verification.

**Reproduce:** `python3 -B answers-next/paired.py` (3.11+, ~74 MB download, processed in memory). [Archive](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/archives/context_runs.tar.gz) and [labels](https://github.com/buaabarty/beyond-localization/tree/1d2eba147b25d167110114b775c2c85e04eebf43/data/context) MIT; source and issues retain upstream terms. Matched 2,029 response texts to API envelopes and 1,694 patch hashes to reports. Recomputed verdicts from test lists and checked the CSVs; 335 empty patches count as failures. [Pinned harness](https://github.com/SWE-bench/SWE-bench/tree/726c5461e2ef52d83cf1ea2107870a8bb3328d57) results reused; no models or upstream code run.
