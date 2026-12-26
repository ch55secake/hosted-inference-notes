# How many file reads can an agent host answer from earlier views?

Internal analysis plan dated 26 December 2026 UTC. This is a local commitment
for a new endpoint on a reused archive. There is no external registration.
Other studies on these histories have already established aggregate counts,
editor behavior, examples of rereading and other results. This study's
cache coverage and file-generation bounds have only been inspected on
development before this plan.

## Sample and stakes

Use the [paper 14 selection](../research-toolrounds/inputs.py) from Nebius
SWE-rebench OpenHands trajectories, revision
`35455389ab51bf5e2306bfd436ef72d0f98bf882`. Keep the smallest SHA-256 of
trajectory ID in each repository and issue. For the SHA-256 of the lowercase
repository name, leading hex digits 0, 1 and 2 give 1,605 development issues
in 350 repositories. Other digits give 4,701 evaluation issues in 1,473
repositories. No selection on outcome. Never invoke archived actions or code.
Keep source, paths, messages and commands out of the released data.

Development exploration counted 16,515 requests for positive finite ranges.
Keeping the latest complete rows after clearing a path on its own editor
writes predicted 2,812 replies, including six wrong predictions. Of the
2,806 correct predictions, 220 had a prior equal range and 2,698 a prior
containing view. Clearing all paths on every non-view predicted only 168
replies. These exploratory rules motivate the comparison below. The main
analysis also imposes observation checks and clears on unsupported views.

Measure ordinary host content-read operations potentially displaced on a
fixed trace. The input to the model must remain byte-identical. The count
of model calls, logical tool invocations, and tokens stays fixed. Actual
disk reads, network activity, latency, charges and solve rates are unmeasured.

## Observations and policy

* Require one editor call paired to the immediately following tool message
  by ID and name, command view, string path, and only command, path and
  optional view_range. Use every pair of integers 1 <= start <= end as
  the primary denominator, including errors, clipping and first reads.
  Also report all paired views, tool observations, assistant turns and issues.
* A source is a complete ordinary numbered response with the exact path
  header, tab, six-column minimum decimal labels, LF and correct one-based
  positions. Require a complete positive finite range of exactly the requested
  length, a complete positive start through -1, or an unranged whole view.
  Remove just one terminal empty field from a whole display ending in that
  field. Keep real blank rows in ranged displays. Reject empty files,
  unsupported line separators, clipping markers and noncanonical responses.
  The analysis assumes an ordinary line representation and stable rendering.
  Use the historical 16,000 character limit before numbering.
* Partition by issue and literal path. Clear that path on every editor
  non-view on it, including failed attempts, or an unsupported response on
  it. Start empty. Keep all accepted observations including hits. Only a
  positive finite request can score. Every hit must reconstruct its complete
  UTF-8 response from earlier rows, header included, with no current payload
  used to form the candidate. A validated implementation needs a fresh
  authorization decision, a trusted generation for the resolved file
  including aliases, and matching representation and scope on every access.
  No production decision may rely on a command spelling or timestamp alone.
* Compare four nested policies in this same stream. Literal requires a
  prior identical finite request. Whole additionally projects prior whole
  views. Single projects any one containing eligible view. Union accepts
  complete coverage by any set of earlier rows. An unbounded cache of
  observations per surviving generation is the common control. Count each
  policy and Union minus each of the other three **with common cuts**.
  Also report response bytes, nonblank hits and multi-line hits.

## Which histories count?

Use a serialized file-generation model. Between accepted observations on
one path in a segment a change is permitted after any intervening non-view
tool action, even a thought or another path's edit. Treat unmatched actions
and new user interventions as potential changes. Allow each path's generation
to change independently at such a gap. No change within an uninterrupted
sequence of views. A background writer would remove this last assumption,
so also give the lower endpoint with changes possible at every gap.
This abstraction deliberately ignores constraints from command contents
and cross-file dependencies. It does not identify actual versions.

A generation must agree on overlapping row strings, file length when a
whole or through-end source establishes it, all observed lower bounds on
length, and terminal-newline status between whole sources. Allow an invisible
change even when observed rows agree. Report contradictions in a read-only
run. If there are any, mark the primary model contradicted, retain all
denominators and separately show results with the inconsistent segments
abstaining. Never silently relabel a contradiction as a valid hit.

Compute sharp coordinatewise minima and maxima over compatible partitions
by dynamic programming on the ordered observations. Check each arm and each
paired difference against exhaustive enumeration on short traces. Validate
with an independent replay of compatible witnesses or exhaustive enumeration
on the evaluation ledger, and a synthetic versioned store exercising
mutations, aliases, changed permissions and formatting. Report how often
a deliberately unvalidated latest-row cache predicts a wrong reply when it
clears only on same-path writes and when it never clears. Make predictions
before checking current response eligibility. Neither control is deployable.

## Primary decision and descriptive checks

The primary statistic is the **minimum paired gain of Union over Literal**
divided by all positive finite requests. Call this useful under the model
only if there is no contradiction, every credited reconstruction is exact,
and the lower 2.5th repository-resampling percentile exceeds 0.5% of all
finite requests. This is a chosen engineering threshold, not a cost claim.
For resampling, pool numerator and denominator in each of 10,000 paired
repository draws with replacement, NumPy default_rng seed 261223, repositories
ordered by digest. Report marginal 2.5% and 97.5% percentiles. These
describe repository variation separately from uncertainty about file versions.

Secondary question: does even the **maximum paired gain over Single** stay
below 1% of finite requests at the upper repository percentile? Report both
bounds, absolute coverage, issue reach, and the assumption that all potential
changes clear cached rows. Show how an extra budget of hidden changes affects
the lower bound for Union. Count changed path-gaps, one per cut regardless
of the number of actions in that gap. Find the minimum feasible cut count,
the lower and upper coverage there, and the extra cuts needed to reduce
coverage to half the unrestricted maximum if possible. Do not interpret a
changed path-gap as a distinct shell command. These are sensitivity checks.
