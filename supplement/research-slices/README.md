# Can better failure reports save a repair agent a source lookup?

In [paper 37](../../preprints/37-failing-paths.pdf), a host attached
up to 2,048 bytes of source to a failing example. One selector used
text search. A second also used two execution paths. Each condition
was assigned to a fresh agent on each of 18 CPython regressions.

| Report | Immediate repairs | Pass, original checks | Reads | All host operations | Reply bytes | Pass, extended checks |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary with frames | 0 | 17 | 33 | 69 | 255,399 | 16 |
| Source search | 1 | 17 | 29 | 65 | 270,118 | 15 |
| Execution paths | 2 | 17 | 26 | 62 | 268,553 | 16 |

The primary comparison of immediate repairs is inconclusive (paired
two-sided sign test, p = 0.50). With paths, seven tasks each saved one
read compared with ordinary reports. Eleven tied. Total host operations
fell 10.1% and reply bytes rose 5.15%. Search alone saved four reads.
The paired interval for the additional gain from paths includes zero.
A read can combine several searches and ranges. These counts measure
commands to the task host. Provider requests, tokens and deployment costs
are unknown. Model attribution for these fresh agents is unavailable.

Three independent test authors working without the submissions produced
[394 further checks](additional.md). The original and extended grades are
reported separately. The tie hides two different repairs. Search and
paths missed other wrapper types. Ordinary and search each missed two
rounding cases by one representable value. Across the 15 tasks all three
methods solve under the broader test, the operation totals are 55, 52
and 50. These results describe this constructed sample.

## Try it on one trusted module

The runtime part is two standard-library files, `packet.py` and
`attach.py`. The second is an example integration for a clean Python
project using the standard unittest runner. It runs the two named tests
locally with the permissions of the caller. Use it only for trusted,
repeatable tests in a disposable working copy. Both must exercise the
selected source file. Choose a nearby passing case, for instance the
same scenario just inside a supported boundary. From that project root
use your own module, test names and description in this pattern.

```sh
python3 -B /path/to/attach.py src/wrapper.py \
    tests.test_wrapper.Wrap.test_edge \
    tests.test_wrapper.Wrap.test_inside \
    --issue "wrap leaves a trailing blank on an exactly full line"
```

The adapter prints a bounded, numbered view to stdout. It records no
locals, sends nothing to a model, and does not edit the source. The
tests themselves may have side effects. Inspect the file for confidential
material first. The adapter can display any selected line or neighbor.
It checks the file contents after running, but cannot detect every change
of version during execution. Tests that run a different installed copy,
subprocesses, background threads, concurrent edits, active coverage tools
and nondeterministic tests are poor candidates. Use ordinary inspection
when the tool declines. Avoid rerunning slow or destructive tests just
to obtain this view.

To integrate in a host that already runs the relevant checks, use
`PathRecorder` as in [example.py](example.py), verify the module revision
and current read permission, and supply the public description including
observed and expected outputs to `packet()`. Call it with just the source,
query and frame lines for the text-search alternative. The shipped
unittest adapter is a convenience example. The study used the direct
library interface on isolated, in-memory modules.

## Recount and replay

Run in this directory.

```sh
python3 -B -m unittest -q test_views test_attach
python3 -B verify.py --paper ../../preprints/37-failing-paths.tex
python3 -B example.py
```

The default verifier does not execute submitted patches. It checks
frozen inputs, hashes for the public Python modules, exact composition
of the edits, application receipts and assignment, rederives the scores
from the recorded per-example outcomes, and resamples paired cases and
modules. Its second tabulation recomputes the primary endpoint directly
from commands and output strings. The optional `--paper` argument verifies
the two data tables in the LaTeX file. Python 3.13 and 3.15 run these
checks. The fixture tests run two small standard-library test cases in
temporary projects.

Only for full behavioral replay, use a clean trusted environment with
CPython 3.15.3. This step executes the included modules with the reviewed
edits. It builds every ticket again, tests the original and fixed programs
and reruns all submitted repairs. It checks location coverage as well.
No model endpoint or archive is needed.

```sh
python3 -B verify.py --retest --paper ../../preprints/37-failing-paths.tex
```

* [protocol.md](protocol.md), `frozen.sha256`, `schedule.json`,
  `instructions.txt` and `launch.txt` fix the experiment. The literal
  token IDENT becomes the six-character ticket ID.
* [issues.json](issues.json), [cases.py](cases.py), [fixes.json](fixes.json)
  and [prepare.py](prepare.py) reconstruct the examples, the target code,
  the assignment and the exact initial reports. The source archive
  contains ten official Python modules and the [Python license](PSF-LICENSE.txt).
  [upstream.json](upstream.json) records Git blob IDs checked against
  [CPython v3.15.3](https://github.com/python/cpython/tree/v3.15.3/Lib).
  The table in [the source index](origins.md) links each issue to its exact commit.
  Modified code and excerpted changes preserve the Python license.
* `work.py` is the exercise host. [events.json](events.json) contains
  its explicit commands and receipt digests, including proposed edit
  text. It excludes agent reasoning. `review.json` records the review
  decision and the digest of the reviewed events. The study used
  independent agent contexts and a shared filesystem with instructions
  limiting access to the given interface. This is a behavioral control,
  with no enforcement by a filesystem sandbox.
* `grade.py` evaluates patches against the eight checks per task.
  [outcomes.json](outcomes.json) contains serialized reference, original
  and submitted results. `analyze.py` makes [summary.json](summary.json).
  `tables.py` produces both paper tables. `localize.py` makes
  [locations.json](locations.json) from the faulty and fixed sources.
  `bench.py` reruns the local time study, overwriting `timing.json`.
  Run it in a copy to preserve the recorded timings and release hashes.
* `extra_a.py`, `extra_b.py`, `extra_c.py` and `additional.py` contain
  the independent inputs and extended scorer. There are 233 trigger
  examples and 161 examples where the original and the reference agree.
  `rounding.py` independently checks the two disputed square roots by
  comparing exact rational products to squared midpoint boundaries.
  `additional.sha256` was recorded before applying the extra checks to
  any agent proposal.

The primary inputs are in Git revision `c95ac4b`. The first outcomes
and the extension plan are in `a40d824`. The additional probe and
reference freeze is `6a2f60f`. No external registration or independent
serving attestation is implied.

A repeat of the unpatched controls exposed volatile addresses in two
exception messages. For reproducibility the release replaces that suffix
with a fixed marker only in original control `equality[2]` and
`type[6]` using zero-based test indices. No submitted result, reference
output, ticket or grade changed.
