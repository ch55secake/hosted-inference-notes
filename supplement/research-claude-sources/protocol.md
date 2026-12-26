# Paper 32 analysis plan

This plan follows reservation.md (b6aa7be) and is intended to precede any
held-out outcome inspection or scoring. Use the fixed owner split across all
tasks and models. The point is to evaluate decisions made before one coding
agent starts. No probes, executions, new inference, best-of selection or retry
are part of a dispatch. No source text, project keys, transcripts, event
content, item-level scores or endpoint identities go in the release.

## Data and prior access

Use the public TestSuiteBench trajectories described in pins.json (GPT-6.3
Astra, low/medium/high/xhigh) and opus-pins.json (Claude Opus 5.5 labels,
low/medium/high). Use the 165 input spec.md byte sizes under the official
public eth-sri/testsuitebench ground_truth/spec tree
1862cc32a857064d56ec2e1a9d9ebf9f6d1ca797. That directory is traced to the
October 1, 2026 commit ad372345a04ecbbf8a371dac1cdd223aca97e238. Pin
canonical path/size/blob metadata in specifications.py. Use no implementation,
branch, test, mutation, time or project-identity feature. Owner is used only
for splitting and stability analysis. Use the public Astra grading export and
the seven pinned matching per-model literal arrays on testsuitebench.com
selected by opus.py. Parse these as text only.

Development covered 55 Astra projects. Explored fixed strategies,
spec-length quintiles and halves, cutoffs at 32/40/48/64 KiB for low-to-medium,
low-to-high, and medium-to-high, and linear prices from zero to 10 percentage
points per estimated dollar. A simple 40 KiB low-to-medium dispatch near the
development median improved on an equal-spend mixture for both objectives
(about 0.68 and 1.04 points). A single 83-point code improvement strongly
affected the development comparison. This is a selected rule. No held-out
grade or score-cost pair was used. Also see prior aggregate exposure in
reservation.md. All-record schema and provenance checks are allowed to
detect label discrepancies before scoring. They include the early discovery
of mixed-version Claude events in some low-effort runs. A transfer to another
model on the same projects is not an independent project replication.

## Measurements and eligibility

The unit is one project's retained run for one model, task and effort. Each
project has unit weight. Code score is the percentage of reference tests
passed including any publisher penalties. Test score is the percentage of
mutants killed according to the published score field. For Astra verify the
explicit failure/error score, not the broader non-passing field. For Opus
use the website's score as published, without assuming its scoring revision
or grading procedure is identical. Keep these endpoints separate.

For Astra compare CSV to the matching website vectors and header model to
recorded launch flags. Cross-check usage against final event usage when
available. Verify cached input, output and charge against the CSV.
For Opus inspect the header, effort, launch flags, initialization, assistant
message models, final CLI model usage keys and other structured model fields.
Count mixed, synthetic or absent identifiers separately where present.
The strict Opus subset requires all three effort records to have intended
model/effort in header and launch, positive matching assistant and result
model evidence, and no identified other model. Unknown, synthetic or missing
assistant model tags do not supply intended model evidence. Count these and
also report any such strict-subset records. Retain all complete publisher-
labeled effort triples in a separate sensitivity comparison. Do not treat a
requested launch model as an independent provider attestation.

All four Astra efforts must be measured. Preserve zero scores and completed
failures. If a required grade, join or cost is missing or contradictory,
record and resolve the discrepancy against the source before claiming a
complete panel. Use the Astra export as authoritative if the site differs.
Do not impute missing grades, treat unavailable costs as free or select
successful runs. Tabulate tool command and return records by native IDs,
including unmatched commands, separate write events if recorded outside
the command stream and return codes when present. Never execute records.

Use one accounting rule within each family. Let U denote fresh input plus
cache writes, R cached reads, and O output including reasoning. Use
C = a (U + 0.05 R + 5 O) / 1,000,000 in estimated dollars. For Astra a = 8
from its pinned grading methodology. Compute U from total input less cached
input and verify against normalized CSV. For Opus a = 4, the high-run
table_summary.json convention, applied to all three levels, using direct
input plus cache creation as U. Cache writes are included once. Compare
with displayed test-generation estimates if available, and document any
differences including the CLI convention at low effort. This is a
standardized generation-only price applied to retained traces, not a bill.
No shared ranking across models. Do not add reasoning tokens twice.

## Decisions and comparisons

The primary rule assigns low if the specification contains at most 40,960
bytes and medium otherwise. Its only input is the byte count available at
dispatch. Primary endpoint is held-out Astra code-generation score minus the
best achievable project-blind mixture of **all four** fixed efforts at no
greater observed mean generation cost. The deployment rule does not know its
eventual cost, so this is not a guaranteed per-job or per-batch spending cap.
The benchmark is deliberately allowed to optimize on the evaluation panel.
Report each constant's mean cost and quality, the route, the active mixture
and its gap. Resolve ties by first candidate in ascending effort order
(constants before pairs). Compare feasible constants and every feasible
two-effort interpolation crossing the route's cost. With one mean spend
constraint this includes an optimum. If none is feasible, report the
infeasibility instead of extrapolating. Give the low/medium chord comparison
when bracketed and the difference to the full frontier. Report the small and
large groups' paired changes and derive how unequal extra cost affects the
chord comparison.

Secondary transfer endpoints use the identical cutoff and the same comparison
on Astra test generation, then each task for strict and all-labeled Opus
(with three constant efforts). Report differences within each cohort.
Always show owner counts, route assignments and empirical fixed baselines.

## Stability and controls

For the primary and transfer endpoints, recompute route and optimized
comparator after deleting each owner. Report extremes and sign sensitivity.
Use 10,000 paired owner bootstrap draws with replacement, drawing the observed
number of owners uniformly with all their projects and re-weighting by
project count. Use sorted owner names and Python Random(32026) with
randrange, restarted for each endpoint. Give 2.5 and 97.5 empirical
percentiles with linear interpolation over sorted finite draws. Count and
exclude infeasible draws explicitly. Treat these as stability summaries, not
guaranteed coverage at frontier kinks, causal inference or familywise tests.

As leverage diagnostics, exclude any project scoring zero under low or
medium, then separately exclude projects whose absolute low-to-medium change
is 25 points or more. Give retained counts and gaps. These subsets depend on
outcomes and cannot be policies. Reprice without a cache discount (R weight
1) as a cost sensitivity. Compare at the identical cutoff low-to-high,
medium-to-high, and the reversed low/medium assignment. For the main model
show capacity sensitivity by assigning medium to the k longest specifications
and low to the rest for k = 1 through n-1, ties ordered by ascending project
key. Give mean gap over feasible k, number positive, and a few fixed
capacities (floor n/4, n/2, 3n/4). No selecting the best k on evaluation.
Other investigations after scoring must be marked exploratory.

This is a replay on the published retained attempts. No main-effect claims
about changing effort, interpolation of within-run stopping, or missing
counterfactual retries. One attempt in each cell does not identify the
expected score for a project's next draw, even if comparison is paired.
