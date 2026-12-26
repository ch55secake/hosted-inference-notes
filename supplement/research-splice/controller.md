# A repair proposal is still a proposal

[controller.py](controller.py) implements the request order with callbacks.
It has no model, test runner, file access, grading data or submission step.
Pass one immutable task and keep the original request and answer in the
client. Each invocation of `rewrite` or `retry` represents a model request.
The example checks in the callbacks determine whether to try another
proposal. They cannot certify a change for delivery.

```python
from controller import Rule, propose

decision = propose(
    Rule.SOURCE_UNIQUE,
    rewrite=client.rewrite_and_check,
    retry=client.retry_with_feedback_and_check,
    on_source=client.search_original,
    on_rewrite=client.search_failed_text,
    has_examples=client.has_executable_examples,
)
if decision.proposal is not None:
    queue_for_independent_review(decision.proposal)
```

This illustrates a client interface. The application supplies the model,
a trusted isolated checker, and the review queue. `rewrite` returns a
`Reply` with parsed candidate text, a visible pass flag and optional public
feedback. `retry` receives that object and uses the original exchange,
including the unparsed response. `on_source` takes no arguments.
`on_rewrite` receives the failed first reply. Both search callbacks return
a `Search` with the first visible survivor and number of distinct passing
spellings. Return `Search(None, 0)` on ineligibility or no survivor.
Avoid mutating the source while testing a candidate. Retain the raw
experiment logs outside the project.

| Rule | When the local search runs |
| --- | --- |
| `FEEDBACK` | Never. Retry on visible failure. |
| `LOCAL` | After the first failure, before retrying. |
| `UNIQUE` | Same, but require exactly one local survivor. |
| `SOURCE` | After the first failure, search the supplied program. |
| `SOURCE_UNIQUE` | After the first failure, search the supplied program and accept exactly one survivor. |
| `BEFORE` | Before either model call, search the supplied program. |
| `BEFORE_UNIQUE` | Same, with exactly one local survivor. |
| `DEFER` | Only after both model calls fail. Search the first failed answer. |
| `UNIQUE_DEFER` | Search once after failure. Accept a unique survivor early. Try the first survivor from a nonunique set only if the retry fails. |

The [experiment](neighborhood.py) fixes the grammar and tests passing
spellings twice. Its [restricted subprocess](../research-mechanisms/worker.py)
is for this benchmark on macOS. Use an appropriate evaluator for the
application. Source search must decline when the original passes the
examples or a check cannot be run safely. No-example tasks bypass both
searches. The caller retains its own revision and permission checks.

## What an erroneous proposal can cost

The [break-even analysis](burden.py) is exploratory, added during
generation before the main and transfer grades. Hold the original
selections fixed. For calls C, solves S, false acceptances F and review
cost w in equivalent requests per false acceptance, compare (C + wF) / S.
If plan 0 is feedback only and plan 1 adds search, the new ratio is
strictly lower exactly when

```text
C0 S1 − C1 S0 > w (F1 S0 − F0 S1).
```

With both solve counts positive the expression follows by multiplying
by S0 S1. The script reports the integer coefficients and the resulting
region for nonnegative w. It also charges the entire observed local worker
duration for each search, including startup and enumeration after the
first pass. These are serial sums across workers. They exclude external
queueing, model startup and the cost of checking the model answers in both
policies. Worker processes can overlap in the experiment. The calculated
time per solve is a sensitivity to those charges, separate from measured
end-to-end latency.
