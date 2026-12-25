# Repair replay · 25 December 2026

**Fix the handoff between file ranking and edit selection first.** In a graph-free replay, 200/413 repairs passed versus 180 at slightly lower modeled spend. A separate Gemini experiment supports selectively keeping the current ticket's discussion. Neither experiment establishes that building a graph pays for itself.

## A graph-free control with native locations

In [Beyond Localization, 25 Dec snapshot](https://github.com/buaabarty/beyond-localization/tree/1d2eba147b25d167110114b775c2c85e04eebf43), every available native Agentless repair prompt (N) showed only the first-ranked file. **If the localizer proposed no edit there, switch before generation to its multi-file function view (released native A).** This check uses the native location record alone. A and N agree on ranked files, proposed edits and related locations for every switch.

* DeepSeek Flash: 76 switches, 75 with edits suggested in later files. N has no archived prompt on these 76. All 26 recovered passes changed a later suggested file. Original 8,192 cap: **180 → 206**; two other missing N requests count as failures. Always A: 215. Qwen3-Coder-30B via vLLM, same rule: **122 → 152** on the same 413 tasks, 101 switches; always A: 150.
* On the 411 with graph data, the same switch to native KGCompass instead yielded **201 vs 204** for A (10 gains, 13 losses), $2.087 vs $1.958 including recorded localization, before graph preparation. These systems also change prompts and patch extraction. This is evidence for recovering lost attempts, not better reasoning on attempted tasks.

**Budget experiment.** In each held-out repository, use the largest 1,024-token step up to 8,192 that keeps the switch policy inside N's original total model spend on the other 11 repositories, using only token lengths. Eleven folds chose 3,072, one chose 4,096. Charge up to the cutoff; reject all 97 overlong replies even if their full patches passed.

| DeepSeek / 413 | Repair calls | Passes | Repair $ | With localization $ |
|---|---:|---:|---:|---:|
| N, original | 335 | 180 | .470 | 1.735 |
| Switch, original | 411 | 206 | .704 | 1.970 |
| N, calibrated caps | 335 | 175 | .294 | 1.560 |
| Switch, calibrated caps | 411 | **200** | .447 | **1.713** |
| Always A, same caps | 413 | 208 | .597 | 1.863 |

Versus original N: 25 gains, five losses, +4.84 points [1.79, 7.14]; **11.2% less per pass**. Fixed 3,072: 199 for $1.697. Conditional on unchanged prefixes and immediate billing stop; a different API cap may change replies. Savings vanish below a 2.96:1 output/input price ratio or after ~37k extra billed output tokens. Recorded test time rose 3,566 → 3,846 seconds; this is not all-in parity.

## Which evidence matters without gold locations?

[Heisler & Fischer, 28 Nov, v1](https://doi.org/10.5281/zenodo.23133980) released native Gemini 3 Flash Preview runs via OpenRouter, 22–23 Aug, temperature .3. I compared two full-graph runs with five removing the highest-ranked non-root issue **before localization**, verifying that all other retrieved entities were identical. Of 186 non-Django Lite issues, one lacked a deletion pair and four lacked a root. Average each issue's test verdicts within each arm, then sum. These are expected passes per single pipeline run, not best-of-seven.

**Keep the top ticket only if its title equals the root's after trimming/case-folding and it has a nonempty `Comment by` entry.** Keep-all: 56.5/181; delete-all: 52.8; title alone: 61.8; title plus comment: **61.9** (+2.98 points vs keep-all [0.60, 6.94]). The comment check itself adds little over title. On the 64 matches, keep vs delete was 28.5 vs 19.4; elsewhere 28 vs 33.4. Excluding two tasks with conflicting verdicts on identical patches: 60.3 vs 55.5. Retrying after no patch recovered 1.0 with the same pipeline vs 1.2 after deletion.

Deletion promoted a lower ticket in 31 cases. Among 43 matches with no replacement and retrieved body equal to the issue body plus [pre-first-commit hints](https://github.com/SWE-bench/SWE-bench/blob/726c5461e2ef52d83cf1ea2107870a8bb3328d57/swebench/collect/utils.py#L269-L308) after stripping attributions and whitespace, keep vs delete was **18 vs 14.2**, +8.84 points [−7.73, 15.76]. Hints are for auditing only. The intervention still uses graph-selected code and can change subsequent localization. Counted issue and code characters fell 3.1% vs keep-all; prompts, usage and prices are unavailable. Equal pipeline count does not imply equal dollars.

## Why the December result needs qualification

* In **411/411** graph packets (G), the first method's path and range exactly match the first developer diff hunk, labeled `oracle` upstream. Its source already appears in original oracle O; native KGCompass returned that exact range just once. The [extractor](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/rerun/extract.py#L95-L108) permits whole-file edits for G/filler/wrong-issue and only shown intervals for O/N. On 139 byte-identical N/O user prompts, N/O/G scored 93/94/98. After 19 empty N patches, O/G/filler/wrong rescued **2/7/8/7**. No proof of independent repeats or a native G arm.
* Across 411, applying the November package's 80% issue-token containment criterion to choose G, otherwise O, gives **257 for $1.219** in repair calls vs 253/$1.469 always G. A different [KGCompass wrapper](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/rerun/kgcompass.py#L228-L240) with ≤5 oracle-enriched method entries (J), retrying O only after no patch, yielded **274/$1.016** vs G→O 262/$1.629. This reversed on Qwen (198 vs 204); it changes both editor and context.
* The issue block links to the actual fixing PR on 149 tasks, all Django (142 new to O). Exclude Django. On 91 title-plus-comment matches, O/G/filler/wrong passed **40/57/42/37**; on the other 131, **73/66/71/69**. Choosing G only on matches yields **130/222 for $.549** vs always G 123/$.871, random allocation matching graph counts by repo 118.87/$.575, and G then O on empty 130/$1.009. Repair only; charging both localizers for screening gives $1.656 vs $1.978 always G. Qwen: 92 vs 90 always G. Switching entire *native systems* on this signal failed on Flash: 95 vs 99 N.
* Of 181 Gemini issues, 109 overlap the 411; on the other 72, the rule gives 17 vs 15.5 keep-all. Conversely on 111 non-Django December issues outside Lite, Flash O/G/screen scored **65/71/75**. Exploratory splits, not prospective validation. On 33/411 the retrieved ticket contained a developer-added line ≥20 non-whitespace characters absent from O; the matches also occur in benchmark hints. A passing patch repeated such a line 23 times with G vs 10 with O. Discussion can supply an answer.

**Next comparison:** directly fetch only comments available at invocation, with identical native code views, edit permissions and spend. [Claude Code Action, 12 Dec](https://github.com/anthropics/claude-code-action/blob/bbf0250c9672175517039bce8e01e0ec1dfc7b23/src/github/data/fetcher.ts#L259-L285) and [Sortie 1.32, 10 Nov](https://github.com/sortie-ai/sortie/releases/tag/v1.32.0) already filter comments. Direct discussion versus graph retrieval remains untested.

## Reproduce

`uv run --no-project --python 3.13 replay.py > results.json` in this directory. ~363 MB public inputs; URLs and SHA-256 in `replay.py` and `results.json`. `gemini.py` handles the deletion experiment. No keys, model calls or execution of downloaded code. The scripts check patch hashes and test lists for December, submitted/resolved IDs for Gemini. Missing patches, overflows and timeouts fail. Paired percentile intervals resample repositories 10,000 times, holding responses fixed; few clusters, selection and model variability remain.

[Screened Lite/Verified tasks](https://github.com/buaabarty/beyond-localization/blob/1d2eba147b25d167110114b775c2c85e04eebf43/tables/text_setup.txt), deduplicated; vendor Flash-1017, thinking off, temperature zero. [Dec 25 cold off-peak](https://api-docs.deepseek.com/quick_start/pricing) $.15/$.60 per million input/output, no cache. A and KG usage recorded; four native localization records charged once per task. N/O/G text [retokenized](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash/blob/60d8d70770c6776ff598c94bb586a859a38244f1/tokenizer.json); on A this understates input by 11 tokens/call and output by 48 total. Graph construction, embeddings, test compute and latency excluded.
