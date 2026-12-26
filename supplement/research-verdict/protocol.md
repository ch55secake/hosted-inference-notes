# Can a test runner explain a failure without repeating it?

26 December 2026 UTC. Internal record before implementing and timing
the new controllers. The fixed 384 problems, both sets of first
responses, visible and reserved counts, costs, and the 50 budget
retries per model are known from [paper 18](../research-gate/README.md).
The [feedback worker](../research-splice/judge.py) has also supplied
messages for the planned paper 20, whose paired timing experiment has
not started. This analysis requires no new model responses or audit
results. It concerns a specific restricted test runner for standard
input and output. It does not assume arbitrary tests may share state.

## Three implementations of one return value

Given the four displayed cases and the complete rewrite, return the
extracted program, whether it compiled, whether it passed and, on
failure, the diagnostic for the retry. Use the exact parser, restricted
executor, example order, output splitting, comparison and feedback
strings of paper 18. Do not strip incidental whitespace from the
diagnostic. All workers use the same operating system and interpreter
restrictions. No worker sees the reserved tests or a model.

* **Split** launches an isolated worker for selection. On failure a
  second fresh worker builds the extracted code and locates the first
  failure again, allowing 250 ms per example. This is the reference.
* **Joined** runs exactly those two functions in one isolated worker.
  It avoids an additional launch. A retry can still execute the same
  example twice and can share interpreter state within that problem.
* **Capture** remembers the last call to the output function inside
  the original 250 ms whole-suite check. On a failed comparison it has
  the example index and actual output tokens. A raised execution error
  has an index but no output. An invalid or empty answer has a fixed
  diagnostic. Emulate the existing message in these cases. On an
  expired whole-suite timer or missing evidence, call the existing
  feedback routine in the same worker. Never give a whole-suite timeout
  the meaning of a single-example failure.

All variants count attempted calls to the output function and use a
new worker for each problem and method. A compilation failure can remove
a worker launch without removing a program execution. The shared
wrapper adds counting instrumentation. Include it in every timing.
Keep the machine's existing single local accelerator job running during
collection. Report concurrent activity. No new accelerator request.

## Enrollment and order

Take all unconditional first replies in paper 18, including the shadow
replies. Require the original raw reply digest, parsed program digest
and visible task packet hash. Fix the order of the 384 problems by
digest of a new salt and task ID, independently by model. For each
problem independently select a random permutation of the three
implementations with a fixed digest-based seed. Run sequentially,
one measurement per arm. Measure 7B first and then 4B. One small
synthetic warm-up per arm per cohort. Do not use a fresh run to
replace a slow or disagreeing observation. Keep failed launches and
timeouts observable. If a controller cannot produce a result the
agreement criterion fails. Store only digests, IDs, time and counters
with the study.

## Decision and costs

The primary question is whether Capture reduces the number of isolated
worker requests versus Split while preserving the entire return value
on every 7B comparison. Require an exact match on every pair and a
positive lower endpoint for the relative reduction in total worker
requests. Report disagreements with the original first verdict and
any of the earlier paper 18 budget diagnostics available as a separate
check. The second model uses the same problems, with different answers.

Measure parent elapsed time from serializing the worker inputs to
receiving and decoding the result, including fresh process startup,
compilation, execution and any repeated call. Record attempted example
executions and worker counts separately. Exclude loading task packets,
writing journals and offline comparisons. Compare both one-worker
methods with Split and each other. Report the strongest one-worker
control even if it is faster than Capture. Include a sensitivity
replacing each worker launch by an additional fixed 100 ms wait.
There is no network in the experiment.

Report each reader separately. Use 10,000 paired resamples of whole
problems in acquisition order using Python random.Random(261229).choices.
Use the 250th and 9,750th ordered relative reductions in totals for
marginal 95% intervals, and count undefined ratios. Report reductions
in worker requests, attempted example executions and elapsed time.
Stratify timing by whether Capture ran before or after its control.
The timing is a secondary endpoint. The worker request count says
nothing about the number of model calls, user-visible tools, problem
solves or whole-agent latency. Agreement on observed failures does not
establish equivalence under timeouts, nondeterminism or mutable state.
