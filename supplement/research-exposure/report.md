# When is it worth putting two files in the same prompt?

25 December 2026 · Follow-up to notes 02 and 06

**Changing neighbours helped citation coverage. It did not improve answers in a small blind check.** At a 32,768-token source cap, changing only which groups met raised complete coverage from 44 to 65 of 110 questions. With a better grouping the comparison was 67 to 79. Two simple views from that same pool reached 81 at about one third the estimated cost. The last two policies differ on just four questions.

## Hold exposure fixed

I used the [14 pinned Python repositories](https://github.com/ScalingIntelligence/proactive-compute/tree/f594a22b55ef5303ab68ff19399a573d2345dda7/proactive/benchmarks) from Talaei et al. and their [SWE-QA-Pro](https://arxiv.org/abs/2603.16124) questions. The packer sees source and question only. For each of 140 questions, scoring follows packing; 110 have resolvable Python citations, with 561 distinct path/line starts within questions. A success requires **one** prompt containing every such location. A citation can be incidental; an [uncited alternative](https://arxiv.org/abs/2612.33656) can suffice.

Rank 48-line passages by lexical relevance. Offer small files whole and remove stride overlaps from longer files. Keep all selected passages of each file together. Admit material only if four groups, each at most half a window, can hold it. Pack the largest bundles into the lightest groups first. Choose the first matching using rank, internal imports and references to uniquely named definitions.

| Six requests | In dispatch order |
|---|---|
| Repeat the partition | AB CD BA DC AB CD |
| Cover every pair | AB CD CA DB AD BC |

Both start with AB and CD. Each file appears three times and each group appears first equally often across schedules. At 32k each schedule sends 18,590,226 source tokens, including headers, from the same 6,196,742-token pool. It contains 805,155 distinct source lines counted within questions, including 510 of the 561 citations. No new source can explain the difference.

Of 110 questions, 27 lack a cited line in the pool, 32 need one group, 33 need two and 18 need three. All 32 one-group cases and 12 of the two-group cases succeed immediately. The other **21** need AC (11), BD (3), AD (6) or BC (1). Ten gains cite exactly two files; eleven cite more. Gains span 12 repositories. Across the three possible initial matchings a random choice averages 43 successes; rank alone reaches 52. The dependency heuristic's 44 is a weak starting point.

There are 320 cited file pairs across questions. Requiring all citations in both files, 238 pairs are available, 117 already together and 121 newly together. In all 18 three-group failures, **the cited bundles would have fit together**. The grouping kept them apart. One extra window of individual files ranked by their links across the initial split reached 72, beating that grouping's six calls.

## Start from a better split

As an exploratory check, repack two groups at a time, moving high-priority files forward without worsening balance. Prioritising implementation paths, then rank, yields **67 → 79**. Eight gains need AC, one BD, two AD and one BC. The paired increase is 10.9 percentage points (descriptive 95% repository bootstrap 3.6–19.6; six repositories contribute). Front-loading rank alone gives 61 → 74, and boosting neighbours of the highest-ranked files gives 60 → 73. These are comparisons on the same data, without adjustment for trying designs.

| Source cap | Initial repeat → pairs | Implementation-first repeat → pairs | Two cheap views | Raw + stripped | Pool in one call¹ |
|---:|---:|---:|---:|---:|---:|
| 4k | 20 → 22 | 22 → 23 | 22 | 31 | 26 |
| 8k | 33 → 40 | 38 → 46 | 40 | 48 | 51 |
| 16k | 41 → 56 | 55 → 62 | 61 | 66 | 68 |
| 32k | 44 → 65 | 67 → 79 | 81 | 82 | 83 |
| 64k | 53 → 70 | 86 → 96 | 97 | 97 | 100 |

¹ Requires relaxing the cap where necessary. Counts per 110; 1k = 1,024 source tokens.

**Two cheap views:** first greedily pack implementation files before tests, examples and documentation, preserving rank within each class. Then pack by ordinary rank, including repeats, using only the remaining allowance for sending the pool once. Skip empty or identical sets. At 32k this sends 4.11M distinct source tokens plus 2.05M repeats. It colocates 11 of the 12 improved-grouping gains, wins three questions against all pairs and loses one (paired interval −1.6 to +5.5 points). At 8k, all pairs instead win seven and lose one.

**Four of five gains still need repetition.** The first view alone gets 76. Delete the copies from the second and it reaches 77. Refill with unseen files and it still gets 77, even though its pooled coverage rises from 81 to 83. Limiting copies to a quarter-window gets 78. The full 81 therefore reflects a trade: two fewer questions with the evidence somewhere, four more with it together.

Twenty pools already fit the 32k cap. On the other 90 the smallest group is at least 90% of the largest in every case. Implementation-first pairing goes **52 → 60** there; the two cheap views score **61**. Spending the same six exposures on three different file-level splits (rank, dependency, implementation) scores **62** of the 63 possible. This gives up the universal pair guarantee.

**Change retrieval instead:** reserving a quarter-window for one omitted neighbour of the leading files changes the raw ranked result from 68 to 72 (five wins, one loss). This is a static lookup before dispatch. The raw and stripped editions from note 06 reach 82 together. Where a wider request is legal, the exact pool reaches 83 by construction; reranking at each pool's allowance reaches 85. Giving one request the entire six-call allowance reaches 102 by buying more code (13.66M tokens sent once).

## The bill

| Policy at 32k | Calls | Complete / 110 | Estimated USD |
|---|---:|---:|---:|
| Implementation-first greedy view | 110 | 76 | 32.02 |
| Same view + ordinary rank, shared allowance | 199 | 81 | 58.21 |
| Implementation-first four groups, AB and CD | 220 | 67 | 59.49 |
| Same groups, repeat / all pairs | 660 | 67 / 79 | 178.46 |
| Raw + stripped | 220 | 82 | 60.59 |
| Wider ranked request at pool allowance | 110 | 85 | 54.44 |

At [Astra standard short rates](https://developers.openai.com/api/docs/pricing), assume $8/M fresh input, $40/M generated, 512 framing and 1,024 generated tokens per call. No cache, retries, merge or local retrieval charge in the table. Repetition is a control: the last four requests cannot add citation coverage. They could produce different answers. Even equal exposure need not mean equal cache discounts: the control repeats two entire prompts, while the pair design repeats only leading groups. No provider hits were arranged.

Against the better AB/CD split, the four extra pair requests cost $118.97, or **$9.91 per extra complete view**. A merger reading all replies and generating 1,024 tokens raises the increment to $122.58. To preserve cost per complete view the increment could be at most $59.49 × 12/67 = **$10.65**. Even free repeated source would leave $19.82 in extra framing and generation. If only a fraction *p* of those 12 gains becomes an additional correct answer, the gross value needed per such answer is $9.91/*p* before regressions. The study cannot estimate *p*.

If the 20 small pools go straight into one call, the better split goes from 72 to 80 for an extra $108.28. Even the cheap second view costs $26.19 against a $2.11 allowance for its five gains.

## Can a reader actually use the connection?

I asked fresh GPT-6.3 Astra Max workers to implement eight small lookup tables reproducing [date-fns 4.1.0](https://github.com/date-fns/date-fns/tree/313b902b9a72c64501074db9bc2b9897d2db5140) ([MIT](https://github.com/date-fns/date-fns/blob/313b902b9a72c64501074db9bc2b9897d2db5140/LICENSE.md)), outside the Python corpus. Two formatters cover short and long delays in four languages. Workers knew the ranges, could estimate missing behaviour, and saw neither checks nor expected outputs. A table passes only if it matches the installed library on every integer in its range. The 796 checks are correlated, not 796 trials.

Here four formatter–locale pairings matter. Six readers provided two four-call policies sharing AB and CD. A and C are the formatters, B Finnish and Korean, D French and Japanese. **AB CD BA DC** repeats; **AB CD DA BC** crosses. Each shows all six files twice, once early and once late (12,904 source tokens total, 4,096 source cap per request). Take the draft with the most relevant files, preferring locale then earlier reader in ties.

| Policy | Tables passing | Inputs passing | USD, completed calls |
|---|---:|---:|---:|
| AB alone | 8/8 | 796/796 | 0.267 |
| Repeat | 8/8 | 796/796 | 1.093 |
| Cross | 8/8 | 796/796 | 1.136 |
| AB + CD + merger reading just their drafts | 8/8 | 796/796 | 0.786 |
| One compact prompt, all six files | 8/8 | 796/796 | 0.079 |

**The first reader had already saturated the test.** The repeated group disagreed on one table and the crossed group on two. CD missed 39 Korean short-delay strings and BC missed 39 Japanese ones. Neither reader had either applicable file for those errors. Plurality also scored 8/8 in both schedules. Holding the locale first and swapping the correct formatter for the other one still gave 8/8. Readers may have known this public library or inferred its patterns. One task cannot establish equivalence.

Removing comments and excess whitespace fit all six files in 3,813 source tokens; both displays matched the CommonJS package in all 796 checks. The compact reader used 323 reasoning tokens versus 5,065 for AB. Both four-call schedules reported 20,862 input tokens including overhead. Prices include reasoning; no hits were recorded. Eight completed requests cost an estimated $1.79 together; rows reuse workers. Two more attempts returned no usable record (DC timed out, DA status unknown); both were retried once. Their charges are unknown. Omitting the retries leaves both policies at 8/8 but breaks the exposure match.

**Decision:** try a ranked implementation view first. If evidence is split, spend the next window on the missing connection. [Aider](https://aider.chat/docs/repomap.html) already ranks dependency-linked symbols, [Repomix](https://github.com/yamadashy/repomix/blob/v1.19.0/src/core/file/fileProcessContent.ts#L32-L55) can compress selected files and [SWELSP](https://arxiv.org/abs/2612.29124) studies direct symbol lookup on other benchmarks. None was benchmarked here. An all-pairs guarantee needs a reason to value unknown pairings, plus a harder answer test where a single partial reader still makes mistakes.
