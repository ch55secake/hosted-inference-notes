# Can a list of source locations save interactions on third-party packages?

Internal protocol for working paper 43, 26 December 2026. The previous
study found a lower observed cost per pass with static locations on 16
CPython tasks. The result was secondary, the old repeat panel used a
different intervention, and each cell had only one session. This test
uses new package issues, two fresh attempts per report, the exact
lexical ranking rule already used and a balanced reversal of launch order.
No participant has received a ticket from this experiment.

## Selection

Three independent authors were each asked for up to six distinct
maintenance problems based on upstream changes to the locally cached
releases of more-itertools 11.2.1, packaging 26.4 and Click 8.5.1.
These are accessible, pure Python packages. Exclude sensitive or unsafe
tasks. Require one faulty module, a recorded upstream change,
a self-contained natural issue and twelve stable example outcomes.
The first example must distinguish the original from the reference and
the second must preserve behavior. Verify the trusted package files and
license records. Confirm that both variants give the same results on a
second run of the examples. Retain every qualifying case. No cherry
picking by the apparent quality of its location list. Document any
exclusions before launching. We know the source fixes and the result of
paper 41. We cannot exclude pretraining exposure or selection effects.
These cases are convenience samples of changes feasible with this host.

## Reports and assignment

Use the [paper 37 host](../research-slices/work.py), its instructions
and the [paper 41 location routine](../research-map/locator.py). Only
the ticket directory changes. Give each participant one module name,
length, Python version, description, observed and expected behavior of
example zero, and the corresponding in-module traceback frames when
available. For the treatment append up to eight location rows within
384 UTF-8 bytes computed solely from the faulty source, the issue, the
public outputs and traceback line numbers. Use no execution traces,
neighboring example, hidden checks or upstream changes for ranking.
Retain any empty output. No additional source excerpt. Record all replies
including an issue delivery, range and literal reads, acknowledgments and
errors. A single request can specify multiple ranges and terms.

Each case appears once in each of four launch blocks. With A for ordinary
and B for locations, use ABBA or BAAB by issue. Assign half the issues
in each package to ABBA by seeded uniform sampling without replacement,
rounding down if needed. Shuffle within blocks with the same generator,
Python Random(2026122643), and record the exact schedule and source hashes
before launch. Issue the same initial instruction except for anonymous
ticket IDs in that order, with no more than three concurrent agents,
a fresh context per ticket, no inherited conversation or model override.
The host does not verify the underlying checkpoint. Retry infrastructure
failures only before first issue delivery. Grade an abstention, a missing
valid edit, an unsafe action, an execution failure or a 25-second timeout
as a failure. Review every submission for unrelated system access,
answer tables and attempts to interfere with grading. Run only reviewed
edits. Require all twelve outcomes to match the reference exactly.
Each session ends after the first accepted submission. Never return
test results to a participant. A missing session leaves the experiment
incomplete.


## Measures and uncertainty

Primary endpoint. Count every host operation including failures in
the numerator. Divide by the number of fully matching repairs. Compare
B minus A over all assignments and give the change relative to A.
A condition with no passes cannot win. Reserve a claim of an observed
reduction without a measured tradeoff for fewer operations per pass,
fewer total operations, at least as many passes and no greater total
reply bytes. Equal pass counts do not prove equal quality.

The planned two-sided randomization test compares the absolute rate
difference against all balanced reallocations of ABBA within each
package, holding observations at their assigned issue and period.
Count ties and undefined reallocations as extreme. The sharp null is
no report effect on any session's observed grade or operations. The
randomization analysis assumes no interference, assignments independent
of outcomes, and no allocation effects other than the report. Use
alpha 0.05 for this one primary test. Give 95% percentile intervals
for the absolute and relative difference using 20,000 issue draws
with replacement, keeping all four sessions together, stratified by
package. Use seed 2026122643 and linear interpolation. Disclose undefined
resamples.

Secondary measures. Report reads, operations per assigned repair, raw
pass fractions, immediate passes, rejected requests, total reply bytes
and the analogous intervals for the differences in operations per
assignment, pass fraction and relative reply bytes. Count changes in
issue-level operations and pass totals. Show separate totals by
package, by first and second pair of blocks, and with each package
dropped. For comparisons on joint successes pair sessions of the
same issue in blocks 1 and 2 and separately in 3 and 4. Reverse the
two B repeats within each issue for a pairing sensitivity. Tabulate
how often two runs under the same report disagree on pass status.
Report the fraction of first reads consisting exclusively of literals,
sessions ever using a literal, first and later read bytes and operations
on common passes. Keep these analyses descriptive.

No inference about provider calls, tokens, pricing or elapsed time from
operation counts. Any measurements of report generation time must be
labeled supplementary, using the frozen source and query without
running the task during measurement. Reproducibility of the checks
and arithmetic is distinct from the repeatability of agent behavior.
All analyses outside this plan are exploratory.
