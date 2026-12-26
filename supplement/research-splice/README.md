# Where should the next repair attempt start?

[Initial plan](design.md) · [Fixed comparisons](protocol.md) · [Task
membership](membership.json) · [Checksums](frozen.sha256)

This experiment follows identical Python repair attempts through literal
editing, bounded local changes and model retries. It distinguishes repairs
that pass the examples from those that also pass the reserved tests. The
main cohort has 412 faulty submissions on 154 RunBugRun test problems.
The 48 training problems used for development are separate. The transfer
cohort contains all 164 Python HumanEvalFix tasks.

The [model](../research-address/model.sha256) and
[restricted evaluator](../research-mechanisms/worker.py) are shared with
other studies. The task packets and generated code stay outside the repository.
The macOS worker is specific to these benchmark materials. It is unsuitable
as a general service for executing untrusted code.

[Online controller](controller.md) · [Reproduction and isolation](reproduce.md) · [Independent counter](verify.py)
· [Two toy repairs](test_example.py) · [Secondary checks](followup.md) · [Worker timeout](recovery.md)

## What changed

A complete rewrite was stronger than either edit format on these short
programs. Once it failed, searching the supplied source for a single
passing variant could avoid a retry. The baseline and intervention below
use identical first answers. Every displaced retry has an observed reply.

| Python cohort and rule | Model calls | Joint solves | False acceptances |
| --- | ---: | ---: | ---: |
| [RunBugRun](test.json), feedback | 592 | 242 | 6 |
| RunBugRun, unique source before retry | 563 | 266 | 8 |
| [HumanEvalFix](he.json), feedback | 185 | 130 | 17 |
| HumanEvalFix, unique source before retry | 182 | 133 | 17 |

The relative reductions in calls per solve were 13.48% and 3.84%.
The latter interval includes zero. These are policy replays of local
model calls. A rule that intervened before either request displaced five
existing solves on HumanEvalFix even with the uniqueness requirement.
See the [order comparison](he-order.json), [worker costs](test-burden.json)
and [shorter time limit](deadline.md).

## Check the records

From this directory run the following commands with Python 3.11 or newer.
They use standard-library accounting and never run a submitted program.

```sh
python3 -B verify.py
python3 -B test_controller.py test.jsonl he.jsonl
```

The offline verifier recomputes the main estimates and sampled intervals
from numeric ledgers including all 144 pilot, 1,416 main and 513 transfer
requests. A separate counter checks core comparisons. The controller test
compares the order of decisions under nine policies on all 576 nonpilot
starts. [Policy tests](test_policies.py) include a case where a visible
pass suppresses a better repair.

The [decision digests](choices.json) were recorded before the two reserved
audits in commit `448a300e0918c58fe7382cd852bdd76ab6ca7fa6`. They bind
the scored records to those choices. They do not independently establish
the correctness of any generated program. See [the second audit](recheck.py)
for the check under longer time limits.
