# Additional comparisons after seeing the primary result

The 40-task comparison has been opened. These checks were chosen after
seeing a 30.59% reduction in the two-job cost ratio, a 25.70% reduction
with consistent names and a 25.93% increase in serial agent seconds on
the job comparison. The two-Sonnet baseline solved 80.25%, against 84.4%
for either cross order. Do not treat new comparisons as confirmatory.
Keep the original endpoints unchanged.

1. Use the independent session projections in research-claude-bench.
   Check identity, grade, cost, task and execution arithmetic. Count
   reported language model calls and include all failed attempts.
2. Remove the product assumption for different systems. Preserve
   the two empirical attempt distributions within each task. Find
   sharp upper and lower bounds on the proportional saving and
   the common pass fraction over *all* joint distributions with
   these marginals. Use the same pairing for both orders. For the
   compatible-name analysis keep tasks of unequal sample sizes.
   Validate computational bounds against exhaustive small examples.
3. Give a cost and coverage comparison with repeated attempts of
   a single system up to all five slots, without replacement, plus
   low-cost alternative sequences of at most three attempts. Include
   the best mixtures of the non-switching policies at the spending
   of S then O when a match is possible. This retrospective envelope
   is for interpretation only. It cannot select a run by looking at
   held-out outcomes. Include paired task uncertainty on the fixed
   two- and three-Sonnet controls.
4. Check how an additional charge per second or per rejected attempt
   changes the ranking. Examine the effect of *discarding* a true
   first success as well as accepting a failure. Report errors and
   apparent savings separately. Show full-grid results for the
   sensitivity. The assumed error rates are illustrative.
5. Separate attempts whose published generation followed a Harbor
   retry. Exclude those attempts in a sensitivity without attaching
   zero cost to an earlier failure. Do not extend the job denominator
   to unpublished attempts. This does not price infrastructure errors.
6. Present the cross-harness timing comparison for Astra and Sonnet,
   including all the limits on comparing time across jobs. Use both
   orders, a task interval and whole-trial seconds. Price remains
   undefined. Treat any apparent timing lead as descriptive.

No re-opening of the decisions on task inclusion, price source, model
consistency or primary contrast. All follow-ups use the same 765 records.
