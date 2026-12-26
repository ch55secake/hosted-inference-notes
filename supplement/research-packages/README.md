# Do Short Source Lists Help on New Packages?

[Paper 43](../../preprints/43-location-transfer.pdf) tests an addition
of at most 384 UTF-8 bytes to a single-file issue report. In 72 fresh
repair sessions on 18 issues, the list reduced host operations per
passing repair **14.44%**, with 3.25% more bytes returned. It typically
put a numbered range into the first read. Each issue received each
report twice. The serving model was unspecified.

## Try it on one Python module

Copy just [hint.py](hint.py) anywhere. From the project root, use an
interpreter that can parse your source. No package install is required.

```sh
python3 -I -S -B /path/to/hint.py src/wrapper.py \
  --issue "wrap adds a blank line after an exactly full row" \
  --observed "two lines" --expected "one line"
```

Paste the output at the end of the existing issue. Each row gives a
declaration, its inclusive range and a candidate line. The list gives
the reader options. It does not restrict later searches. Provide
`--frame 37 --frame 83` to include known traceback lines in this file
from outermost to innermost, or omit them. Use `--issue -` to read an
issue from standard input. Unmatched input produces no output.
The script reads and parses a local file under the current directory
without importing it, running tests, changing the file or contacting
a model. Review the names before sharing them. The script is separate
from the experiment implementation and exactly reproduces all 18 lists
on the distributed inputs. For an option that runs two trusted tests
see [paper 41's adapter](../research-map/README.md).

## Observed effects

| Report | Sessions | Reads | Host operations | Reply bytes | Passes on 12 checks | Passes on 36 checks |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary | 36 | 92 | 165 | 622,910 | 32 | 30 |
| Locations | 36 | 78 | 150 | 643,156 | 34 | 32 |

Operations include issue delivery, all reads, the one rejected
submission and all accepted submissions. The planned endpoint charges
failures too. Rates of 165/32 and 150/34 give a change of −0.744
operations per pass. The 95% issue bootstrap interval for the relative
change was −21.27% to −8.33%. The two-sided, balanced randomization
test gave 26/8,000 or 0.00325 for the rate. The exploratory test of
operation totals alone gave 682/8,000 or 0.08525. The two extra passes
are two attempts on the same packaging issue. Every permitted allocation
gives one group two more passes. Only 26 also save that group at least
15 operations. Removing the single grade-changing issue leaves
151 and 132 interactions, respectively, with 32 passes each.

All 72 edits handled the visible example. The first 216 probes across
the issues caught six incomplete edits. A separate set of 432 probes
by authors blind to the results caught four more on the same Click
usage case. The additional analysis gives a 14.77% reduction in
operations per passing edit. The original endpoint stands. Neither
test suite establishes correctness in general. These are host
interactions. Provider requests, token bills and latency can change
differently.

## Verification

Keep the sibling [research-slices](../research-slices/README.md) and
[research-map](../research-map/README.md) folders. Run here with
Python 3.13 or 3.15. The first two commands use locally recorded outputs
and never execute participant edits.

```sh
python3 -ESB -m unittest -q test_packages
python3 -ESB verify.py --paper ../../preprints/43-location-transfer.tex
```

In a trusted disposable environment with CPython 3.15.3 on POSIX,
the following command additionally runs all reviewed edits and
regenerates the reference outcomes. The process limit is 25 seconds
per example suite. These subprocesses have the caller's permissions.

```sh
python3 -ESB verify.py --paper ../../preprints/43-location-transfer.tex --retest
```

### Reproduction record

* Revision `f4063a8` fixed the [protocol](protocol.md),
  [initial instruction](launch.txt), [schedule](schedule.json),
  [inputs](inputs.zip) and [release observations](basis.json). The
  earlier host and ranker are pinned in [prior.sha256](prior.sha256).
  [common.py](common.py) regenerates the reports and allocation.
* [Click](commands.md), [more-itertools](iterables.md) and
  [packaging](versions.md) document the original changes, adaptations,
  input digests, release archives and licenses. Each subject starts
  from a current release with one change reversed.
* [events.json](events.json) contains explicit host commands, submitted
  edits and response sizes and hashes. [review.json](review.json)
  records the screening decision. [score.py](score.py) replays receipts,
  grades and counts. [analysis.py](analysis.py) recomputes the estimates
  from [outcomes.json](outcomes.json). The verifier checks the exact
  distribution independently by equal swaps of opposite sequences.
* Revision `b67e9ee` recorded the primary evidence and [supplementary
  plan](extension.md). Revision `f542d4e` fixed all additional test code.
  Revision `4b01033` aligned the recorded controls with the iterator
  author's final edits to four preservation examples before any additional
  candidate grading. [challenge.py](challenge.py) checks those controls
  and the [expanded results](extended_summary.json). One input outside
  this set, `Version(b"")`, conflicts with the issue's broad expectation.
  Both the release and faulty implementation raise TypeError on it.
* [sensitivity.py](sensitivity.py) reports exploratory omissions and
  alternative costs. [timing.py](timing.py) measures the in-memory
  ranker alone, with ten rounds per task after a warmup. [tables.py](tables.py)
  prints the manuscript rows with `--extended`. The default verifier
  checks them against the LaTeX source when `--paper` is supplied.

No provider call or download is needed to verify these results.
Behavioral replay cannot establish what another agent would do.
