# Recovery of the main local search

26 December 2026 UTC. The first pass of local tree selection on
the 412 RunBugRun test submissions began after the first model
responses and direct interval decisions were complete. It ended on
an unhandled `subprocess.TimeoutExpired` in the parent after one of the
restricted workers reached its 60-second outer wall limit. This is
separate from the inner limit of 25 milliseconds per trial.

The batch writer in [local_run.py](local_run.py) waits for the complete
list of results before saving any. It wrote no choices. There was no
identifier in the exception and no partial answer was recovered. The
first process ran for approximately two minutes, including outstanding
jobs. That one-off interrupted research batch is excluded from estimates
of the cost of running a policy once. It required no new model calls.

We repeated local tree selection on the entire main cohort with the
same worker, parser, tasks, seeds, search order, budgets and three
workers. [The wrapper](recover_choices.py) catches only the original
60-second timeout, records an aborted search with no local candidate
and charges the measured duration of the failed worker, including
startup. It does not retry individual submissions. A failed worker's
inner trial count cannot be recovered. Any total of completed inner
trials in an arm containing an abort is a lower bound. That task
remains enrolled. Other errors still stop the run.

This change occurred during main feedback generation. No test or
transfer candidate had been scored on withheld checks. First replies,
direct choices, feedback, retry eligibility, development records and
transfer tree choices were unchanged. The [synthetic tests](test_recovery.py)
cover timeout accounting, forwarding successful returns and propagation
of unrelated errors.
