# Zero2Repo transfer of the ordering comparison

Two prospective archive checks use the same 50 case labels. [The first plan](protocol.md) covers standardized token cost on Claude Sonnet 5.5 (S) and Opus 5.5 (O). The [later amendment](astra.md) compares solve time for S and GPT-6.3 Astra (A). Internal records `0b15bc0` and `d39311a` respectively precede opening those comparisons. The first Claude results were known when fixing the timing amendment.

The [trajectory index](https://huggingface.co/datasets/Amorth710/Zero2repo_Trajectory/blob/df4217feaee3921e169986d3b462efe3d50c58d7/runs.jsonl) is pinned to the 25 December 2026 revision. [The release card](https://huggingface.co/datasets/Amorth710/Zero2repo_Trajectory/blob/df4217feaee3921e169986d3b462efe3d50c58d7/README.md) marks the license “other”. The [benchmark license section](https://github.com/Gradient-Data/Zero2Repo/blob/683e9a17b14631b84085685d7bfd129d09dd8e9d/README.md#license) excludes the trajectory release. This package includes analysis code, fixed identifiers, hashes and aggregate results. Keep any permitted individual projections local. The scripts download only the single index and check its exact SHA-256 before parsing selected rows. No sessions, deliverables, repository contents, model calls or remote execution are required.

## Summary

Under a reliable pass/fail check, each cross-order comparison uses all nine combinations on each case. A failed first slot incurs its full charge and triggers a clean second attempt. A successful first slot stops the policy. Each order has the same pass indicator within every pair. Cases have equal weight. These 450 paired combinations reuse archived records. The uncertainty unit is a whole case.

| Order | Successful pairs | Mean estimated USD | USD per success | Mean solve seconds |
|---|---:|---:|---:|---:|
| S then O | 94 / 450 | 41.340 | 197.904 | 6,278.92 |
| O then S | 94 / 450 | 41.556 | 198.939 | 6,225.45 |
| S then A | 122 / 450 | — | — | 4,226.99 |
| A then S | 122 / 450 | — | — | 3,957.84 |

The standardized cost reduction from starting with S instead of O is **0.52%** with a paired case bootstrap interval of **−0.31% to 1.60%**. It fails the positive lower endpoint criterion. One-hour cache writes yield 0.48% and matching the same attempt number gives 0.52%. The [published rates](https://platform.claude.com/docs/en/about-claude/pricing) are a scenario. The index supplies no dollar field. All Claude rows have complete usage, and their total equals fresh input plus cache reads, cache writes and output. The code uses integer nanodollars and the rates in the protocol. No Astra price is assumed.

The prespecified solve-time reduction for S first relative to A first is **−6.80%** with interval **−12.75% to −2.86%**. Reversing the denominator gives a **6.37%** reduction for A first, with interval **2.78% to 11.31%**. Two distinct Astra slots pass 86 of 300 combinations in 1,736.77 seconds on average, a higher observed pass fraction and shorter mean time than either cross order. Comparisons describe the released samples. Tokenizers, harness behavior and run conditions may differ. Solve seconds do not include a modeled verification delay.

The flag comparison stops on the first timely submission regardless of grade. It produces 66 and 87 passes for S then O and O then S, and 66 and 120 passes for S then A and A then S. All denominators are 450. This gate misses successes attainable with reliable checking. A second attempt is never reached when Astra goes first under the submission gate. The publisher's final `reward` determines success throughout. A replay reward or timely submission alone cannot substitute for it.

[The exploratory diagnostic](diagnostic.json) was added after the main analyses. On 37 of 50 Claude cases none of the six attempts passed. These cases account for 95.72% and 95.22% of estimated spending in the two orders. Every pair on such a case requires both solves, making the case contribution identical in either order. There are 35 analogous time ties for S and A. This decomposition explains the ties without omitting cases.

## Verification

Run here with Python 3.11 or later. No packages are required. The first two commands run offline, check all release digests and exercise synthetic policies including 729 possible six-slot flag configurations.

```sh
python3 -B verify.py
python3 -B -m unittest -q test_transfer
```

For an independent replay, choose a private directory outside the checkout. The two projection commands use HTTPS. Subsequent commands read local files only.

```sh
LOCAL="$(mktemp -d)"
python3 -B project.py "$LOCAL"
python3 -B time_project.py "$LOCAL"
python3 -B evaluate.py "$LOCAL"
python3 -B timing.py "$LOCAL"
python3 -B verify.py --local "$LOCAL"
```

* The source digests appear in both plans. `frozen.sha256` fixes the first plan and case list. `astra.sha256` adds the second plan. `SHA256SUMS` covers the release files.
* Each projection requires attempts 1, 2 and 3 for every system and case. Each requested and resolved ID agrees exactly with its provider-prefixed submitted ID on this revision. Claude uses Claude Code 2.1.280 and Astra uses Codex CLI 0.166.0. The labels give no independent evidence of per-step routing. The index has no reliable count of model requests or tool calls.
* `selected.jsonl` and `timing-selected.jsonl` are local numeric projections with identifiers. Both include the same 150 Sonnet records. Each pair of systems has 300 complete durations, output counts, total counts, final grades and submission flags. Timing uses integer centiseconds. Astra and Claude token counts remain provider-specific.
* [summary.json](summary.json) and [timing.json](timing.json) tabulate the two gates, controls and aligned-index pairing. Repeats use all six ordered distinct-slot pairs per case. `raw_sums` records integer counts over the combinatorial design. `spend` and `long` are estimated nanodollars, `time_cs` is centiseconds, and `misses` counts attainable pair successes lost by the gate. Bootstrap draws repeat the original order of [cases.txt](cases.txt) with replacement. See the plans for exact ranks and seeds.
* The independent checker reconstructs the prices using a second arithmetic expression, replays both gates over all orders and controls, verifies the shared Sonnet records, and reconstructs the intervals using case indices and exact rational reductions. It checks the exploratory tied-case decomposition separately.
