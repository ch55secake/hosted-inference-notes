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

To verify the pilot from this directory, run `python3 -B verify.py pilot`.
The numeric ledger retains all 144 pilot requests. The second counter
checks every attempted format and the model calls displaced by the
policies that avoid requests. The [policy tests](test_policies.py)
include a case where an apparent success suppresses a better repair.
