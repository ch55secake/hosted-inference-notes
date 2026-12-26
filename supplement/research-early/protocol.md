# How much can two baseline reruns change a coding-agent decision?

26 December 2026. This internal plan precedes measuring any eligible outcome or cost. We inspected the public data card, setup definitions, measurement code and outcome-free design fields. The publisher already discusses rerun drift and differences across benchmarks. A general aggregate summary outside this selection was visible during source discovery. We did not inspect the retained rows' outcomes, per-run costs, failure texts or associations. The original request-level stopping idea was abandoned at design inspection. In this source, running costs are indexed by prompt results and do not supply a trajectory of model requests.

## Population and selection

Pin [HalfToken runs](https://huggingface.co/datasets/mertdurukan/halftoken-runs/tree/bb24d8824d322d53b4e2de9e6297bc777a02b251) at `bb24d8824d322d53b4e2de9e6297bc777a02b251`. The SHA-256 of `runs.jsonl` is `ac62544f27b6654be47d014b1c2b6de036ae0aad349391ac2160b3f37ec1508c`. Retain pure `claude-sonnet-5-6`, Claude Code 2.1.358. These are published labels. No independent serving attestation or native request data is available. No earlier-version rows, alternative models, other tasks or other arm comparisons enter this test.

Use these fixed task labels in lexical order.

* Django includes `accept-header`, `admin-deferred-fk`, `cloned-union`, `date-overflow`, `jsonl-separators`, `negated-null`, `sliced-formset`, `xor-joins`.
* Small projects include `billing-bug`, `config-spec`, `ledger-feature`.

The eight Django labels exclude two sensitive subjects. No source programs or task instructions are required. The setup overlap determines the contrast. At GitHub revision [9b9516f](https://github.com/mertdurukan/halftoken/tree/9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e/bench), `arms.mjs` defines both stock labels as `settings({})` and `concise` by `methods("concise")`. The latter is the common intervention in both final files and the Django screen. The publisher chose what to carry forward. The study cannot remove that selection or isolate the prompt from implementation details. This is a test of a decision within blocks, not a new randomized trial.

| Source | Setups | Rounds | Rows |
|---|---|---:|---:|
| screen-django.ndjson | stock, stock2, concise | 1–2 | 48 |
| final-django.ndjson | stock, concise | 1–5 | 80 |
| final-small.ndjson | stock, concise | 1–10 | 60 |

Require this exact rectangular design, no repeated slot, valid `0 <= passed <= of`, positive `of`, strictly positive recorded `cost` and complete final grades. Check constant denominators within each file and task, and flag mismatches. Stop on malformed or missing slots. Count any exact duplicate numeric fingerprints built from cost, input, output, cache reads, cache writes, turns, seconds and check counts across rounds of an arm within a file. Retain all published rows, disclose overlap and withhold a disjoint-round claim for affected comparisons. Verify duplicate fingerprints between screen and final for provenance only, with no cross-file effect calculations.

A successful run has `passed == of`. Use the published CLI list-price estimate as recorded. Every cost, quality or contrast compares setups on the same label and rounds within one source file. Never pool outcomes across files. The execution code rotates arm order and can launch jobs concurrently. A round index is a blocking variable. It is neither a shared seed nor a verified chronological order. All analyses are conditional on this finite archive.

## Decision and A/A calibration

Let B be the selected stock reference and C the candidate. On two rounds, select C if its total cost is at most 90% of B's and it has at least as many fully successful runs. Otherwise retain B. Apply this per task without tuning. The 10% minimum represents a practical margin. Retain the same pass gate for 0%, 5% and 20% sensitivity checks, breaking exact cost ties in favor of B. Report cost and pass gates separately.

The primary A/A endpoint is the number of the eight screen tasks on which the recommendation about concise changes across references. Hold both concise observations fixed. In each of the two rounds substitute either stock label as B, making four reference histories. Report stable rejection, unstable and stable adoption counts and split the unstable tasks by how many of the four recommend adoption. Compare the all-stock history to the all-stock2 history separately. Across the six unordered reference-history contrasts per task count changed recommendations attributable to a cost-gate flip alone, pass-gate flip alone or both. Report component flips that leave the joint recommendation unchanged.

As a negative control, compare one baseline history to its complementary history. Report how many of the four orientations per task meet the joint gate and each component alone. For individual stock pairs report absolute cost difference relative to their arithmetic mean, median, range and number with a pass disagreement. Give the number of rounds where the cheaper baseline appears at least 10% cheaper. Repeat the orientation exercise **at suite level** over all 65,536 assignments of one stock record to each of the 16 task-round slots. Apply gates to total recorded dollars and total full passes. Enumerate likewise for concise versus those references. This is a sensitivity to a choice of reference. No orientation defines a null probability, sampling distribution or significance test.

## Fresh-index reliability within each final file

The primary reliability panel is final-django. Apply the same rule to rounds 1 and 2 on each task, then score that frozen choice against rounds 3–5. Repeat separately in final-small on rounds 3–10. Give recommendation persistence and reversals when the joint and component gates are recomputed on reserved rounds. Define precision only if some tasks were selected. For the selected policy, always stock and always concise, report mean dollars per run, full-pass fraction, cost per full success as the ratio of totals when defined, and changes relative to stock. Include mean reported turns as a separate descriptive interaction count.

Compare against uniform assignment of concise to the same number of labels. Enumerate all subsets of that size. Report the uniform comparator's expected total cost and passes, the ratio of these expectations, and the number of alternatives no dearer and at least as successful with at least one strict improvement. Report the number of ties. The comparator holds adoption volume fixed and does not select by held-out outcomes. Call targeting favorable in a panel only if its spending is strictly lower than both stock and the uniform expectation, and passes are no lower than both. When assignment is constant report the lack of targeting variation. Report all-concise performance even if targeting qualifies.

As cost context, treat piloting two extra candidate attempts per task as an incremental experiment above two stock attempts. Divide this cost by the mean savings per later suite round relative to always stock, rounding up to a whole number of rounds. State no positive break-even if savings are nonpositive and flag any pass decline. The estimate assumes unchanged future means. It gives no deployment forecast.

For a prespecified stability check, enumerate all possible two-round pilot subsets within each final file, with all remaining indices for validation. Report adoption frequency per task, selection-count range, held-out spending and pass-difference ranges and how many partitions meet the same favorable criterion. These partitions overlap. Do not treat them as independent observations, choose an optimal threshold, or claim generalization to unseen tasks. If discussing two successes under independent Bernoulli sampling, label that calculation illustrative only. Keep qualitative claims proportional to eight and three task labels.
