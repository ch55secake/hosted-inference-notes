# Can a repair agent skip the first request?

[Study plan](protocol.md) · [Inputs](membership.json) · [Request rule](router.py)
· [Local decisions before inference](../research-colab/routing.json)
· [Reconstruction](reproduce.md)

Start with a buggy Python submission and four runnable examples. Search
the original program before asking for a rewrite. Skip the first model
call only after exactly one distinct passing edit, no timeouts and a
second execution of the same text in a fresh worker. The local search
tries at most 192 changes. A confirmed answer is still a proposal. The
four examples do not establish correctness.

We chose 384 problems that were absent from paper 15 and reserved
34,993 other input/output comparisons. We ran all searches before
requesting any model replies. Of the 384 searches, 252 reported no
survivor, 61 reported one and 71 reported several. Five workers hit
the outer timeout. The process recorded at least 56,327 examined edits
and 57,029 visible executions. Discarded worker counters cannot enter
those lower bounds.

Fifty tasks had one confirmed answer satisfying the complete rule.
We committed [which 334 first calls to make](../research-colab/routing.json)
before observing any model answer. We used the same decisions on both
models. There are three policies.

* **Always** asks for a rewrite on each task. This reference combines
  the 334 first replies with the 50 otherwise omitted replies collected
  after the live passes.
* **First** stops after the local answer or a single model reply.
  Its request count comes from the actual pre-call decisions.
* **Budget** starts from First and spends the saved calls on feedback
  for visibly failed model attempts, in task order. It does not retry
  any locally accepted answer. The longer retry can cost more than the
  displaced first request.

[The staged implementation](../research-colab/phases.md) ran both roles
on one Apple silicon machine. No task evaluation occurred in the model
process. We counted the shadow batch as research expenditure. Each
comparison charges only the work its policy would reach, assuming
unchanged outcomes and costs. This gives a reconstructed serial time.
A live system with scheduling, network delays or prompt reuse can have
different latency and costs.

## Outcomes on the 384 new problems

| Reader and policy | Model requests | Passed all tests | Accepted then failed | Requests per pass |
|---|---:|---:|---:|---:|
| 7B Always | 384 | 152 | 14 | 2.526 |
| 7B First | 334 | 169 | 23 | 1.976 |
| 7B Budget | 384 | 172 | 23 | 2.233 |
| 4B Always | 384 | 140 | 12 | 2.743 |
| 4B First | 334 | 154 | 21 | 2.169 |
| 4B Budget | 384 | 156 | 21 | 2.462 |

Across the 50 omitted questions First gained 19 solves and lost two
on [7B](results-7.json), for a 21.77% reduction in requests per pass
(paired 95% interval 15.41–28.06%). On [4B](results-4.json) it gained
19 and lost five, saving 20.93% [14.11–27.81%]. The requests fall by
13.02% before dividing by successes. A [second audit](checks.json)
allowed twice as much time. It preserved both differences in solves.
The [individual changes](recount.json) expose the wrong acceptances.
On each model only 40 of the 50 local answers passed the reserved tests.

## Verify the decisions and arithmetic

Use Python 3.11 or later with assertions enabled. These commands do not
run a model or a benchmark submission. The first checks the 384 original
skip decisions against both ledgers. The recount uses a [separate counter](recount.py)
that imports neither the original controller nor the estimator. It
reports the identifiers of every gained or lost solve and each change
in false acceptance.

```sh
set -e
python3 -B ../research-colab/precommit.py
for size in 7 4
do
    python3 -B estimate.py "$size" | cmp - "results-$size.json"
done
python3 -B recount.py | cmp - recount.json
python3 -B checks.py | cmp - checks.json
```

The [reproduction guide](reproduce.md) covers the three phases and
the independent audit at both timeout settings. The supplement contains
digests and decisions. Recreating a grade requires the corresponding
program and tests. A numeric ledger alone cannot establish a pass.
