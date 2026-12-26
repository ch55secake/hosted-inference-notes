# Implementation of the order comparison

This follows the [internal protocol](protocol.md). It is dated
26 December 2026, after the local routing decisions and while the
first 7B batch was running. None of the reserved grades for these
problems were available. We add two descriptive checks. The first
applies the same finite-sample bounds to Early versus Late, where
there are no unmeasured displaced retries. The second applies the same
paired contrasts to each pair of single-request rules on both readers.
Neither changes the primary decision rule.

The [controller](route.py) receives three functions. Its only inputs
to a branch are whether local search returned an offer, whether the
first answer passed the examples, the chosen order and the presence
of an optional retry. It does not execute a program, inspect a grade
or authorize a change. [Path tests](test_route.py) enumerate the
control flow including both settings for the success of a retry.

The [replay](replay.py) joins each problem to the visible and reserved
ledgers of the earlier studies by original identifier, first reply
digest, number of held-back checks and role. It checks the original
commitments and ordered method launches. Every first answer is the
one returned by that reader on the unconditional rewrite. An answer
obtained after closing the live queue has exactly the same standing.
The optional second answer always comes from the new paired
comparison, even on an issue that also received a budget retry.

A missing retry has a separate state. It is the final step, so its
unknown result cannot affect which actions a policy requests. When
any reached cost is missing, omit absolute time and token totals for
that route. The difference between Early and Late still has a known
serial time because they perform exactly the same retries. The
unknown cost cancels. For solves the identical unknown binary
outcome also cancels, but requests per solve still depend on the
common number of missing successes. We give the extrema as well.

The first call duration and visible check, the feedback construction,
the second call duration and check, any additional effort to recover
a repeat, and local search and confirmation of the original are charged
to each route that reaches them. Durations are recorded at the source
resolution and converted to integer nanoseconds before addition.
Token input and output are reported separately. A weighted comparison
uses four input tokens per output token. Each timing contrast assumes
the action takes the same time across routes.

The [tests](test_replay.py) include a wrong local answer displacing
a successful retry, a missing shared reply, a missing displaced reply,
a changed outcome at the longer timeout, a failed confirmation, an
undefined efficiency ratio and joins to the previous study's synthetic
trials. A grid of 900 count settings compares the analytic bounds
with exhaustive enumeration of feasible unseen successes.

```sh
python3 -E -s -S -B -m unittest test_route test_replay
```
