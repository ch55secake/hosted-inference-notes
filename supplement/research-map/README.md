# Can a List of Source Locations Replace a Search?

[Working paper 41](../../preprints/41-source-locations.pdf) compares a
normal failure report, locations selected by words and exception frames,
and locations also using execution evidence. Both lists use up to eight
named ranges within 384 UTF-8 bytes. A different agent gets each ticket.
All code uses the Python standard library. Keep the sibling
[research-slices](../research-slices/README.md) directory in place.

| Issue panel and report | Passes | Reads | Host operations | Reply bytes | Operations per pass |
|---|---:|---:|---:|---:|---:|
| New, ordinary | 11/16 | 36 | 68 | 273,817 | 6.18 |
| New, lexical | 12/16 | 31 | 63 | 261,110 | 5.25 |
| New, execution | 11/16 | 29 | 61 | 262,573 | 5.55 |
| Repeat, ordinary | 16/18 | 35 | 71 | 262,028 | 4.44 |
| Repeat, execution | 15/18 | 32 | 68 | 260,444 | 4.53 |

On new issues, execution locations reduced operations per pass by
10.3% at the same measured pass count and 4.1% fewer reply bytes.
The matched task interval for the rate change spans −18.8% to −1.4%.
The whole-file interval extends to zero. Lexical locations had the
lowest observed rate and one additional pass on this panel. There
was only one session per issue and report. Total operations include
every issue, read and submission. They do not measure provider calls.

The first read included a numbered range on 5, 15 and 16 of 16 new
issues respectively. Searches remained common. The observed saving
comes with larger first reads. On the repeat panel, one extra failure
on small floating-point products outweighed three avoided reads.
Under the eight initial checks both repeat arms pass 17. The table
uses all 538 checks for those 18 tasks. Each of the 84 submissions
matched the one public example it received.

[checks.py](checks.py) verifies the two rounding discrepancies by
exact midpoint comparisons and the single extra lexical pass. The
exploratory [request breakdown](behavior.json) reports UTF-8 bytes
in first and later reads. The truncation field counts replies above
the 12 KiB source budget due to the extra truncation notice.

## Print a list locally

Run from the root of a Python project with an interpreter that understands
the syntax of the selected file. This command parses the source and
prints only locations. It does not import the selected module.

```sh
python3 -B /path/to/research-map/locations.py src/wrapper.py \
    --issue "wrap leaves a blank at the end of an exactly full line"
```

To incorporate execution, add `--failing tests.test_wrap.Wrap.test_edge`
and `--passing tests.test_wrap.Wrap.test_inside`, substituting two named
unittest methods from a trusted project. This option imports and runs
the tests locally with the user's permissions. Use it in a disposable
checkout on fast, repeatable cases. Both must exercise the same selected
source. Test fixtures can have side effects. Existing tracers, other
threads, subprocesses, generated sources and concurrent changes can
invalidate the observations. Check access rights and confidentiality
before sharing names or frame data. No provider request is made by the
adapter. The study harness called `locate()` directly and supplied public
observations, target frames and the two traces from the example runner.

## Offline verification

Run from this directory. The first two commands work with Python 3.13
and 3.15. They do not execute any proposed repairs.

```sh
python3 -B -m unittest -q test_locations
python3 -B verify.py --paper ../../preprints/41-source-locations.tex
```

Only in a trusted disposable environment with CPython 3.15.3, run the
following to regenerate the assigned prompts, rerun each proposed change
and compare the full set of observations with the stored results.

```sh
python3 -B verify.py --retest --paper ../../preprints/41-source-locations.tex
```

## Inputs and audit trail

- The [protocol](protocol.md), [initial instruction](launch.txt),
  [schedule](schedule.json), `frozen.sha256` and `prior.sha256` pin the
  trial before the first assignment in private revision `b32ad40`.
  The default session model was used without a model override. We have
  no independent record of the serving checkpoint.
- [The upstream index](origins.md) links each new task to its source
  change. `modules.zip` contains eleven CPython modules and the Python
  license. `modules.json` records byte digests. `upstream.json` records
  the Git identifiers compared with the release tree. The JSON and Python
  files named `cases_a`, `cases_b` and `cases_c` specify the modifications
  and the twelve inputs for each task. [Paper 37](../research-slices/origins.md)
  supplies the other eighteen tasks. The two sets are kept separate.
- `trial.py` reconstructs the schedules and prompts. `score.py` checks
  each explicit host receipt against the source and submitted edit. It
  reads the behavioral observations by default. A separate process for
  each submission enforces a timeout during replay. These processes
  have regular user permissions. Inspect code before running it.
- `events.json` contains host arguments, reply sizes, hashes and edit
  attempts. There are no reasoning messages. `review.json` pins the
  reviewed events. All participants used new conversation contexts with
  instructions limiting them to the task host. They shared a filesystem.
  The host records only operations it receives.
- `basis.json` records the original and reference behaviors.
  `outcomes.json` includes observed results for the submitted repairs,
  `effect.py` computes the paired comparisons in `summary.json` and
  `tables.py` prints the numeric rows of both main tables.
  `explore.py` compares projection coverage with upstream changes in
  `coverage.json`. Its diagnostic is exploratory. For a pure insertion,
  both adjacent anchors must be in the union of reported ranges when
  both exist.
