# Explicit waits and the time cost of retry order

Working paper 35 measures one component of the elapsed-time comparison
in [paper 30](../research-frontier/README.md). On 39 common tasks, the
Sonnet-first order used 1,222.67 additional agent seconds per task.
Compatible timer requests contribute 384.83 seconds to this difference.
The largest contributor accounts for 50.4% of the timer term. Even the
most favorable assignment in a post hoc stress test, giving Sonnet
credit for all 441 detected timers, leaves a gap of 557.86 seconds.
These calculations hold the recorded grades and paths fixed. No
trajectory establishes that a request could have ended earlier with
the same effect.

## Design and provenance

* The [protocol](protocol.md) was recorded as 705b37a after exploration
  on the 11 development tasks. The task split, labels, grade and time
  comparisons were already known from work on the same archive.
* The [provenance note](provenance.md) records the initial implementation
  and the correction of an ATIF delegation field before test extraction.
  Revision 1ca8247 fixes the [implementation manifest](implementation.sha256).
  All six files listed there remain unchanged.
* The main replay covers [development](dev.json) and [test](test.json)
  separately. The [pairing stress test](stress.json) and its code and
  checks were added after seeing the main result. The stress test uses
  the certified assignment helper from paper 30.
* [Input hashes](inputs.sha256) pin the sibling files used in the replay.
  The identity files give the exact SHA-256 per trajectory. Only class 4
  Sonnet 5.6 and Opus 5.6 trajectories are opened. A missing or changed
  input stops the run. [Public job provenance](../research-claude-bench/README.md)
  and the [screen and split](../research-frontier/protocol.md) are shared
  with the earlier study.

## Verification

Use Python 3.13 with assertions enabled. No external Python packages
are required. Run here, keeping the sibling research directories in
place. Specify the location of the manuscript if it differs.

```sh
python3 -B -m unittest
python3 -B verify.py --paper ../../preprints/35-explicit-waits.tex
```

The 17 synthetic tests include checks for ambiguous results, concurrent
agents, invalid timestamps, explicit background launches, date formats,
shuffle expectations and exact coupling bounds under unequal sample
sizes. Standalone verification checks local digests, aggregate numeric
identities and all three tables and the figure when given the paper.
No trial-level data or action text from the archive appear here.
The aggregate files alone cannot reconstruct the per-task bootstrap
or the pairing optimization.

To repeat every extraction and comparison, use the private input cache
described in the [public trial supplement](../research-claude-bench/README.md).
Set `TB` to the root directory containing the local ATIF tree.
Only numeric aggregates are written to standard output by the individual
analyses. The verification command compares both split replays and the
post hoc stress calculation in memory and checks the two baseline order
times against paper 30.

```sh
python3 -B verify.py --root "$TB" --paper ../../preprints/35-explicit-waits.tex
python3 -B analyze.py dev --root "$TB"
python3 -B analyze.py test --root "$TB"
python3 -B stress.py --root "$TB"
```

The analysis is passive. It does not evaluate commands, call a model or
use a network. It discards messages and reasoning, examines structural
fields and applies a restricted timestamp parser to terminal clock
output in the prespecified cases.

## Reading the numbers

The `own` and `common` blocks pool each model's retained trials over
its own support and the shared tasks respectively. Counts of calls
appear as `n`, and `us` fields are microseconds. The mutually exclusive
dispositions follow protocol order. Separate `flag_` counts may overlap.
For example, both backgrounded test timers also carried timeout markers.
The shuffle control reports expected counts and expected nominal
durations, which can be fractional. The `date_` fields describe the
subset with a syntactic clock inquiry. These clock outputs are evidence
of timing with no guarantee of process identity or reliability.

The `primary` and related comparison blocks report seconds per task,
fractions on the unit scale, and signed differences. A positive gap means
more time for Sonnet first. The charged terms are each system's mean
seconds multiplied within task by the other system's pass fraction,
or the corresponding matched mean under equal-rank pairing. Their
difference gives the order gap. Bootstrap and deletion ranges use
entire tasks. The share difference uses ratios of equal-task means,
which can differ from simple trial totals with unequal support.

In the stress test, `none`, `compatible` and `detected` indicate the
timer credit to Sonnet only. The `product` uses independent draws,
`marginal` gives the conservative sorted lower bound and `assignment`
gives the jointly attainable minimum under fixed empirical trial
frequencies. All three quantities are in seconds per task.
