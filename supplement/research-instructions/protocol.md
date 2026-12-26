# Do instructions to batch work reduce coding agent interactions?

Private analysis plan, 26 December 2026, paper 44. The design was
recorded after inspecting the publisher's benchmark report, code, public
documentation and metadata. We know previous findings for the settings
reused from papers 40 and 42. We have not computed the primary comparison
or inspected its individual outcomes. This is a retrospective reanalysis.
We cannot claim blinding to published findings or prospective assignment.

## Scope and design

Lock [HalfToken runs](https://huggingface.co/datasets/mertdurukan/halftoken-runs/tree/bb24d8824d322d53b4e2de9e6297bc777a02b251)
and the [source records and runner](https://github.com/mertdurukan/halftoken/tree/9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e/bench)
by SHA-256 digests in [design.py](design.py). Require exact `claude-sonnet-5-6`,
Claude Code 2.1.358 and the same single model key in each original
record. Use the same eight Django issues and three small project labels
as paper 40. Restrict analysis to the following published repetitions,
including every grade for the selected cells. Never combine results
across source files to price a policy or compute a pooled contrast.

| File without extension | Tasks × rounds | Settings | Rows |
|---|---|---|---:|
| screen-style | 8 × 3 | slimskills, style, stylebare | 72 |
| final-django | 8 × 5 | stock, concise | 80 |
| screen-django | 8 × 2 | stock, stock2, concise | 48 |
| screen-tools | 8 × 2 | slim, slimconcise | 32 |
| language | 8 × 3 | stock, chinese, turkish, turkishIn | 96 |
| final-small | 3 × 10 | stock, concise | 60 |
| default-small | 3 × 10 | stock, slimskills | 60 |

All 448 slots must appear once in each source with matching measurements.
The sorted key digest is
`e6ee205738f6a9430870d0b8ee8cfc088c8c2d5ce9346cd1f1505c33d32c263b`.
Project records to settings, task and round indices, grade counts, per-tool
request counts, CLI turns, tokens, menu size, answer and interim character
counts, estimated dollars and elapsed seconds. Never execute any
published program. Omit task text, prompts, event bodies and failure
messages. Check all 188 overlapping rows against paper 40's CSV and
32 against paper 42. The other 228 are new to this collection. Check
duplicate numeric fingerprints within each task, including across
source files. Report discrepancies and withhold the affected comparisons
if inputs cannot be reconciled.

## Primary comparison

Ask whether the custom style that explicitly directs the agent to group
work (`style`) improves on the same restricted menu and skills settings
with the built-in Concise style (`slimskills`). In `screen-style` use all
24 paired slots. The main endpoint is the relative change in the number
of recorded tool requests per fully accepted attempt. Divide all calls,
including those on failures, by the number of runs passing all checks.
A missing denominator gives an undefined rate. Also report the absolute
change. Count all tool names, using only nonnegative integer counts, and
compare the runner's turns separately. A lower observed rate will be
called a reduction without a measured tradeoff only if total requests
also fall, total CLI turns and client cost do not rise, and full passes
do not fall. This criterion cannot establish equivalent quality.

Resample entire tasks including all rounds with replacement within
each comparison, keeping the two settings together. Use 20,000 draws
from Python Random(2026122644) separately for each comparison with
lexical task order, linear percentile interpolation at .025 and .975,
and counts of undefined draws. Report intervals for the primary change
and the relative change in calls, reported turns, client estimate and
output tokens and for the absolute pass-fraction difference. Treat these
as task-composition sensitivities. For the primary comparison also
enumerate all 256 exchanges of the two labels across complete tasks
and give the fraction at least as extreme on the absolute magnitude of
the raw rate difference, counting ties and undefined results. This
describes exchangeability sensitivity. The public archive gives no
verified randomization law. No confirmatory significance claim.

## Secondary checks

* Compare `stylebare` with `style` and with `slimskills`. Only the
  frontmatter flag changes between the two custom settings. On a
  deployment using the short prompt this flag may have no effect.
  Use each variant separately. Do not claim it removed instructions or
  that the custom style was effective in every recorded session.
* Compare `stock` to `concise` in final-django, final-small and
  screen-django. Compare the second stock label against the first
  and Concise against the second on screen-django. Also compare
  `slim` to `slimconcise` in screen-tools and `stock` to `slimskills`
  in default-small. The latter changes several settings at once.
* Use language as a separate check on changing the instructions. Compare
  the Turkish report with and without its added English-work instruction
  (`turkish` to `turkishIn`). Also give stock to each language setting.
  Different reports can change phrasing and information. No claims about
  internal reasoning, language ability or translation quality.
* For each comparison report totals, by-round totals, within-task
  directions, request breakdown by tool, the four paired grade cells
  and request differences on joint passes. Check the range after dropping
  each task and how often CLI turns equal requests plus one. Do not
  equate CLI turns or tool requests with provider calls. Calls grouped
  in a single shell command may leave the underlying work unchanged.
* For the primary comparison report the same change after subtracting
  the last answer's measured characters from total visible characters.
  Describe final and interim counts and client token totals separately.
  Character counts cannot decompose billed output tokens. Avoid strong
  timing claims in a concurrent runner.
* Compute separate comparisons for final-django and final-small removing
  a whole task at a time. Note whether a lower interaction count transfers
  with unchanged grades on these data. No threshold tuning, intervention
  ranking by test outcome or general claims from eleven distinct tasks.

Separate additional analyses from the plan. The visible settings,
existing source and numeric projection support replay of arithmetic,
not independent verification of the actual prompt, grading environment,
number of backend calls or ability of a new user to reproduce the effect.
