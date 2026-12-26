# Study 33 · Eliminating a utility launch from literal file writes

The standalone manuscript is `33-literal-writes.tex`. Its primary result is
a frequency in archived agent requests. A separate controlled test measures
how one such write behaves on an Apple silicon host. Neither stage measures
an end-to-end change in agent quality, latency, spend, model calls or tool
requests. No archived command is run.

## What the counts mean

We took the 11 development and 40 held-out tasks fixed by
[`research-frontier`](../research-frontier/protocol.md). The plan and
implementation were recorded before this held-out replay. These are internal
repository records on a previously studied public archive. The requested
model must match the ATIF header and every named agent step, with at least
one named step. An additional count admits just the target-labelled steps
of excluded trials.

| Held-out system | Consistent trials | Tools | Direct writes | Eligible body repeats | Extra per 100 tools, 95% interval |
|---|---:|---:|---:|---:|---:|
| Claude Sonnet 5.6 | 200 | 16,439 | 1,149 | 0 | 6.99 [5.00, 9.51] |
| Claude Opus 5.6 | 187 | 16,232 | 2,037 | 2 | 12.54 [9.30, 16.45] |
| GPT-6.3 Astra | 200 | 12,885 | 0 | 0 | 0.00 [0.00, 0.00] |

Each direct match permits at most one fewer external utility invocation
when the execution conditions hold. The logs establish syntax. They do
not establish successful redirection, ordinary tool resolution, freedom
from side effects in the suffix or a change in wall time. A body cache
gets one optimistic credit per recurrence within task and system. Full
eligible commands never repeat in these cells. Relative to the body
cache, the numerator therefore counts distinct bodies. Zero matches in
Astra makes resampling degenerate. The 7.2% upper bound in the paper
concerns the probability of any match in another comparable independent
task, calculated as `100*(1-.05**(1/40))`.

The separate Read control stores complete structured text results and
keys on all arguments. Prior observations are consulted before comparing
to the new reply. A sibling call may never supply an observation.
The most recent previous trial differs visibly in 43 of 325 Sonnet and
15 of 35 Opus predictions. Requiring agreement across at least two
completed trials still misses twice in 159 Sonnet predictions. The two
Opus agreement predictions provide little evidence. For read reuse,
a verified snapshot and rendering context remain necessary.

## Recheck from the numeric files

Use Python 3.11 or newer with assertions and the standard library.
Run the following commands in this directory. The recorded version was
Python 3.13.15. The paper path may be supplied wherever the source is kept.

```sh
python3 -E -s -S -B verify.py
python3 -E -s -S -B verify.py --paper ../literal-paper/33-literal-writes.tex
python3 -E -s -S -B -m unittest test_counter test_orders
```

The first command verifies the manifests, cell schemas, model and task
order, exact descriptive estimates, complete paired bootstraps, an
independent implementation of the primary bootstrap, timing summaries and
the retry-order sensitivity. The second also reconstructs the three
numbered tables and the figure in the standalone source. The last
command exercises only synthetic inputs in memory. The archived timings
are never rerun by these commands.

- `protocol.md` fixes the design. The private collection records the plan
  in commit `da6870e` and the implementation in `3096c5b`.
- `implementation.sha256` binds the plan, parser, execution tests, original
  timing pairs, development cells and shared split files. Its SHA-256 is
  `6dc4d6d849f4a94a683e1258898bae93cf4075e22b44075a327cea7dcb066989`.
- `observations.sha256` binds that manifest and the frozen held-out results.
  Its SHA-256 is
  `b6491ec4269afcbbe9710f02fe6f7beb9608a32062b28e1d69ee5023fb0ef1ef`.
- `audit.sha256` binds the preceding observation manifest and the checks,
  sensitivity calculations and documentation added afterward.
- `dev.jsonl` and `test.jsonl` contain one cell per model and task rank.
  The rank is one-based within the indicated split. The digest in a cell
  covers the canonical JSON array of ordered file digests. Each cell
  records scheduled and classified trial counts and both inclusion rules.
  Absent numeric keys in a rule mean zero. No task, command, path,
  user text, file contents or tool output is present.
- `dev.json` and `test.json` are exact outputs of `analyze.py`. Whole
  tasks are resampled together. Each model and profile uses the same
  seeded sequence of ranks. Missing denominators suppress intervals.
  Different calls within a trajectory are never resampled independently.

## Optional raw replay

The [Terminal-Bench](https://www.tbench.ai/) jobs are
[Sonnet](https://hub.harborframework.com/jobs/5559045d-9e34-59e4-b0cf-ef4825aa86b0),
[Opus](https://hub.harborframework.com/jobs/2415032e-4962-550f-8fb8-3ca5264efa13)
and [Astra](https://hub.harborframework.com/jobs/4b30c4e8-e97e-5c34-9e4f-05dfc27246f6).
The [ATIF](https://docs.harborframework.com/agents/atif) files stay outside
the release. A local root should contain `dev-map.json` and `test-map.json`
mapping trial UUIDs to full task labels for the selected trials. Use only
the three requested jobs and the 51 shared task IDs. Each task should
have five trial IDs per job. Put each raw v1 file at
`atif/SPLIT/MODEL/TRIAL.json` beneath that root, using the submission
labels `claude-sonnet-5-6`, `claude-opus-5-6` and `gpt-6.3-astra`.
The counter uses the labels actually reported in each file for eligibility.
It drops reasoning fields at parse time and does not consult grades.

```sh
python3 -E -s -S -B verify.py --raw /path/to/local/root
python3 -E -s -S -B counter.py /path/to/local/root test > /tmp/study33.jsonl
python3 -E -s -S -B analyze.py /tmp/study33.jsonl test > /tmp/study33.json
```

Trial IDs define a lexical, hypothetical retry order. In an exploratory
analysis after scoring, `read_orders.py` enumerates all orderings of
the strict trials within each task. It stores numeric summaries in
`read-orders.json` and independently reproduces the main lexical counts.
The field `sum_120` scales the sum over k! permutations by 120/k! for
k available trials. This gives equally weighted order means across tasks.
The minimum and maximum totals require hindsight. A live runner
cannot use those orderings prospectively. No simulated successor calls are used
after a changed observation.

## Optional authored shell experiment

The archive reader cannot send commands to the execution tests. Those
tests take no data input and create isolated temporary files. Use ordinary
Bash installations resolving `cat` externally and `printf` as a builtin.
The recorded differential run used /bin/bash 3.2 and Bash 5.3.9 from PATH.
The timing program expects Bash 5 on PATH. Each process uses a fixed
minimal environment with /bin and /usr/bin for utility lookup.

```sh
python3 -E -s -S -B -m unittest test_literal
python3 -E -s -S -B bench.py > /tmp/study33-fresh-timing.json
```

Seven authored bodies crossed with two redirects, three prefix forms
and two interpreters gave 84 comparisons. A wrapper counts invocations
and delegates to /bin/cat. The timing experiment removes the wrapper.
`timing.json` contains all 200 paired observations in nanoseconds. The
original median minus the replacement median need not equal the median
paired saving. The reported deciles use sorted positions 4 and 36 of 40.

The fixed 64 KiB grammar covers a range where the replacement was slower
on this host. The exploratory 8 KiB subset was chosen after timing and
before held-out scoring. The one-second-per-trial calculation divides
1,000 ms by the observed mean number of direct matches. It assumes every
match is eligible, fully sequential, with no other overhead. The local
measurement cannot establish those assumptions on a benchmark host.

The recognizer measures syntax. A production runner must still enforce
its normal authorization and execution rules. The optional command after a directory change can
be skipped if that change fails. Never evaluate untrusted archive text.
