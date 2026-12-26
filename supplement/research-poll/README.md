# Does a running command need another model call?

Paper 31 separates visible terminal polls from opportunities to delegate a
specific wait. This is a measurement study and a small POSIX reference
implementation. It does not change an installed client.

## Results

* The [Terminal-Bench evaluation](test-summary.json) has 200 GPT-6.3 Astra
  sessions and 9,612 ATIF-reported inferences. There were 3,016
  `write_stdin` actions. The [broader recount](recount.json) found 2,061
  inferences whose only visible actions were empty-input polls. Of those,
  1,261 collected exits on every poll. An empty input can yield important
  information.
* [The fixed definition](protocol.md) found 73 solo exit collections
  after silent launches and a sole-session notice, with the same output
  limit and no visible message. That covers 0.759% of inferences. Only
  30 meet the ten-second time proxy. These counts do not establish what
  would happen to grades or provider requests if the transcript changed.
* On 47 Zero2Repo test projects the relaxed rule found
  [four matches](native-test-summary.json). We withheld the rate per
  inference because 4,663 token-count events corresponded to 4,654
  usage records. The nine unmatched windows contain no terminal action.
* [The process experiment](host.json) measured 144, 96 and 84 responses
  for a short yield, a conditional extension and a long yield. Early
  progress arrived after 82 ms with the extension and 226 ms with the
  long yield. [Nine real verification commands](workloads.json) needed
  30, 30 and 27 responses. None triggered the conditional extension.
  They finished within the ordinary yield or reported progress.

## Host primitive

[quiet_wait.py](quiet_wait.py) accepts an existing noninteractive POSIX
`subprocess.Popen` handle. Use separate binary pipes, `stdin=DEVNULL` and
one exclusive reader. The caller owns cleanup, termination, any retry and
all permissions. Only grant more time when a silent timeout should be
followed by more waiting. Progress arriving after the ordinary yield may
be buffered until the hard boundary. A cancellation event interrupts the
wait and leaves the child alone. The byte cap returns partial data with
reason `limit` and the same waiter can resume. Deadlines are subject to
operating-system scheduling. See [test_wait.py](test_wait.py) for examples
including cancellation, resumption, pipe pressure and nonzero exits.

## Offline checks

Run here with Python 3.11 or later on a POSIX host. These commands need no
model, downloaded package or third-party code execution.

```sh
python3 -B verify.py --paper ../../preprints/31-waiting.tex
```

This runs 19 tests, checks all digests, enumerates 40,880 idealized schedules,
recomputes both terminal summaries and uncertainty from task counts,
reconstructs both sets of local timings and checks all three LaTeX tables.
The authored subprocess tests take about a second. Native summaries and
the post hoc broader recount have aggregate checks only without raw data.

The [split](../research-frontier/protocol.md), [public job and trial pins](../research-claude-bench/README.md)
and [native session pins](../research-judge/sessions.json) are shared with
papers 30 and 34. For full reconstruction follow the Terminal-Bench
acquisition guide and set `TB` to that private directory. Use the
[separate native fetcher](../research-judge/fetch.py) to populate another
private directory outside the checkout. Observe the source terms. The
first command below connects to the public archive. The second runs offline.

```sh
python3 -B ../research-judge/fetch.py "$NATIVE" --fetch --workers 3
python3 -B verify.py --terminal "$TB" --native "$NATIVE" --paper ../../preprints/31-waiting.tex
```

No archive program is run. The parser reads the pinned raw bytes as
inert JSON. Native per-project records stay outside the release. Timing
repetitions use only the authored fixtures and our research checks.

```sh
OUT="$(mktemp -d)"
python3 -B bench.py --run "$OUT/schedules.json"
python3 -B workloads.py --run "$OUT/checks.json"
```

[The local workload specification](workloads.md) explains the schedule,
comparison of output bytes and single normalization for elapsed unittest
time. Both runners refuse to overwrite existing measurements. New timings
may differ. The [original table](timings.json) and [verification runs](local.json)
record stream digests and elapsed times only.

## Chronology

Internal commits `a5a7312` and `9518c5c` froze the structural plan and
parser after development. Commit `f5bc19d` fixed the process schedules,
and `7e1270e` recorded the additional local workload before running it.
The broader empty-poll count, token shares and independent header parser
are exploratory. The two native development and test summaries keep
three schema cases separate from the other 47 projects.
