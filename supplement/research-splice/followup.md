# Secondary checks on the Python repair pilot and fixed cohorts

26 December 2026 UTC. These checks follow the primary protocol. The
pilot outcomes and the fact that 21 HumanEvalFix rewrites failed visible
selection are known. The transfer responses, audits and outcomes of
alternative placements have not been inspected. The main test responses
have yet to be generated. No search rule will be chosen from the holdout.

- Check every distinct selected program per task again in a new process.
  Give each visible suite one second. Double the time budget for the
  independent checks. Keep the HumanEvalPack limit unchanged. Preserve the
  original selection and count all failures of the more generous audit.
  Report all changes to joint outcomes. The pilot changed one quoted
  replacement from timeout to pass when allowed more time.
- Inspect zero-length placements and failed programs accepted by a normal
  compiler but rejected by this evaluator. For failed rewrites compare
  the Python syntax tree to the supplied original before generating edits.
- Use existing calls for an ordering control. Try the source before
  either call and use the rewrite and real feedback retry in order if
  needed. Separately try the local search on the first failed rewrite
  only after both calls have failed. The latter cannot displace a
  successful retry, at the cost of keeping every paid attempt. Also
  check an early search requiring a unique survivor, with deferred
  fallback for nonunique lists, and an early cap of 32 mutations.
  Charge the full measured search when testing the 32-trial rule.
  Compare both successes and extra false accepts.
- Price model calls by observed input and output tokens, at illustrative
  fresh-input and output weights 1 and 4. Compute the local-work allowance
  before model generation time per joint success would rise. This excludes
  cold startup, feedback formatting, model loading and host/network costs.
  No end-to-end serving latency inference.
- These are descriptive analyses. Both earlier primary questions and
  the prespecified retry comparison remain unchanged.
