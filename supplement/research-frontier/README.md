# How much can retry order save in coding agents?

Working paper 30 compares two clean attempts per task with a binary check
after the first. The two orders of any fixed pair have identical pass indicators
by construction. Their resource use is measured separately. This study replays
public trials. No model was run again.

## Findings

| Workload and measure | First order | Reverse | Relative reduction | Range over all empirical pairings |
|---|---:|---:|---:|---:|
| Terminal-Bench, estimated dollars per pass, SO | 9.60 | 13.83 | 30.59% | 27.86 to 33.15% |
| Same, requiring consistent 5.6 labels | 9.51 | 12.80 | 25.70% | 22.67 to 28.55% |
| Terminal-Bench, ATIF inferences per task, AS | 57.26 | 76.64 | 25.29% | 24.46 to 26.09% |
| Zero2Repo, standardized dollars per pass, SO | 197.90 | 198.94 | 0.52% | 0.29 to 0.75% |
| Zero2Repo, solve seconds per task, AS | 3,958 | 4,227 | 6.37% | 5.77 to 7.20% |

S is Sonnet, O is Opus, A is GPT-6.3 Astra. SO starts with Sonnet and
launches Opus from a clean checkout only if Sonnet fails. Terminal-Bench
uses Claude 5.6 jobs with the label audit below. Zero2Repo uses 5.5.
Each pairing range holds the empirical marginal distributions fixed and
permits any within-task dependence. Sampling different tasks changes
the marginals. For example, the 95% task bootstrap interval for the
Zero2Repo price reduction is −0.31 to 1.60%. The transfer criterion failed.

The primary SO saving costs 25.9% more agent time and 7.2% more reported
inferences. The separate AS finding uses the steps' `llm_call_count`
fields. The [Codex adapter](https://github.com/harbor-framework/harbor/blob/459ff6ec99417589b7f679d14ddf3b3f0ae4f1dc/src/harbor/agents/installed/codex.py)
creates sequential identifiers from usage events. Counts reflect the recorder
and can differ from provider requests. Two Astra attempts beat both mixed
orders on mean time and observed success in Zero2Repo. No Astra price is
imputed. Reordering is only useful when both systems belong in the plan.

## Try the audit on your own records

Use ascending or unordered independent trials. The CSV header must be
`task,system,trial,passed,amount`. Use one unit throughout, such as
calls, elapsed seconds or cost. Include failures, unique trial IDs
within each task and system, positive decimal amounts and integer grades
0 or 1. Each task needs both systems sampled from comparable starts.
Logs in which the second model was sampled only on first-model failures
usually omit relevant counterfactuals. A clean comparison requires
additional data in that setting.

```sh
python3 -B order_audit.py csv example.csv basic large
```

The two arguments after the file give candidate and reference systems.
The output compares candidate first against reference first. In
[the example](example.csv), the basic-first plan saves 8.33%. The
[report](example.json) shows possible savings from 5.56% through 11.11%
over empirical pairings. A chooser given every pair's cost and grade
could save 19.44% under product pairing. A ten-percent target could be
out of reach for a fixed reversal even though the perfect chooser looks
attractive. The CLI never sends data over the network. Its default maximum
expanded assignment size is 100 rows per task. Set `--limit` explicitly
for larger least common multiples. The assignment routine is cubic.
The `run` callback in [policy.py](policy.py) illustrates the stopping rule
and requires a caller-supplied isolated runner and trustworthy local check.

## Reproduce

Use Python 3.11 or later with assertions on. Start here with the companion
[Terminal-Bench](../research-claude-bench/README.md) and
[Zero2Repo](../research-transfer/README.md) directories in place.

```sh
python3 -B verify.py --paper ../../preprints/30-verified-retries.tex
```

This checks release and plan digests, 19 unit tests, both arithmetic
implementations, all three task splits, 10,000-draw intervals, marker counts,
the terminal assignment bounds, the sample CLI, seven paper tables and
aggregate external arithmetic. A full offline check of the other directories
uses the commands in their READMEs. Raw input recovery is optional.
Reconstruct the two caches outside the repository with the steps in
those same READMEs, set `TB` and `ZERO` to their absolute directories, then run

```sh
python3 -B verify.py --raw "$TB" --transfer "$ZERO" --paper ../../preprints/30-verified-retries.tex
```

This additionally reprojects the 765 inert ATIF files, checks both
local Zero2Repo projections by digest and recomputes the external
pairing bounds. The released external summaries do not contain individual
attempts. Without the source index they allow aggregate checks only.
The numeric comparator tolerates differences up to `1e-10` absolute or
`1e-12` relative when recomputing floats. Counts and recorded digests
must match exactly.

## Analysis history

* [Protocol](protocol.md), revision `9f289ed`, specifies the main comparison.
  [Identity amendment](identity.md), `97684b0`, follows an inspection of
  development records. [Frozen implementation](implementation.sha256),
  `da6870e`, precedes the task comparison. These are internal records.
* [Identity](names.json) records the split-level census. All 255 S and
  all 255 A trials match throughout. Of 255 O trials, 230 match, 15 name
  Opus 5.5 throughout and ten include more than one name. No inference
  about the underlying service follows from names alone.
* [Primary results](results-test.json) include two-attempt controls,
  missing-identity bounds, token price scenarios, false-accept sensitivity
  and paired intervals. [Follow-up plan](robustness.md) records the
  analyses added after the primary comparison. The [exact recount](recount-test.json)
  gives exploratory longer sequences, task-specific arithmetic,
  error scenarios, optimal mixtures and [marker checks](turns.json).
* [Ceilings](ceilings.json) and [transfer bounds](transfer-bounds.json)
  give post hoc upper limits. The primary and timing [external plans](../research-transfer/README.md)
  were fixed separately before inspecting their respective comparisons.
  All controls come from the same three submitted systems in each archive.
  The illustrative CSV is authored data.
