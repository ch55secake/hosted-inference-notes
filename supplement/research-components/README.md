# Which Claude Code Settings Change Tool Use?

[Paper 42](../../preprints/42-claude-settings.pdf) studies 649 matched
Claude Code 2.1.358 sessions labelled Sonnet 5.6. The 223 blocks
contribute 339 new records, with 310 rows already counted in
[paper 39](../research-expansion/README.md). Compare settings within a
file. Several panels use the same issues.

| Baseline to alternative | Recorded tool requests | Runner acceptances |
|---|---:|---:|
| Disable bundled skills on 26 Django issues, two rounds | 194 → 212 | 45 → 45 of 52 |
| Select Concise on eight variable issues, ten rounds | 662 → 518 | 24 → 27 of 80 |
| Select Concise on a reduced menu in the Django screen | 122 → 101 | 14 → 14 of 16 |
| Stock to Max, Django screen | 127 → 83 | 14 → 14 of 16 |
| Stock to Max, unsharded Django | 138 → 90 | 22 → 22 of 26 |
| Stock to Max, unsharded SymPy | 366 → 271 | 35 → 33 of 49 |

Only the first row was the primary test. The change was +0.40 requests
per acceptance, with matched interval −0.22 to +1.11. The client cost
estimate fell 8.2%. Cache creation accounted for the largest component
of that change. These sharded costs describe the runner's cache state.

In the second row 116 of the 144 fewer requests occurred on pairs where
neither configuration passed. Holding the observed twelve joint passes
fixed in number, alternative within-task pairings can give any joint
difference from 19 fewer to 20 more. This illustrates how pairing matters
when a comparison retains only common successes.


## Interpret the configurations

[profiles.json](profiles.json) lists the per-arm settings for inspection.
This is an experiment record. It does not change the current environment.
Stock inherits the runner defaults. Menu (`slim`) removes twenty tools.
Menu+C adds Concise. Menu+D disables bundled skills. Bundle (`slimskills`)
does both. Max adds six tool restrictions to Menu+C, including Agent,
Skill and ToolSearch, suppresses automatic memory and drops the standard
Git instructions. The name Max has no effect on the configured effort.
The screen and the SWE runner have different common settings. Requiring
the missing capabilities would change the problem.

## Compare two settings locally

The standalone [paired tool](compare.py) accepts anonymized CSV data
with one line per matched attempt, as in [the synthetic example](example.csv).
The example has four tasks, two rounds each. Its 46 and 35 total calls
both yield five passes. It is separate from the archive.

```sh
python3 -B compare.py example.csv
```

Use opaque `group`, `task` and `round` labels. Each task belongs to one
group and must have the same set of rounds. Use one group if there are
no strata. Include both failures and successes. The two call counts
must be nonnegative integers and the two acceptance indicators must
be 0 or 1. Use the same grade and counting method for both settings.
All work is offline. The tool reports alternative minus reference and
resamples issues within groups. The four cells 00, 01, 10, 11 list the
block count, original requests and alternative requests by acceptance.
For each attainable number of joint successes, the bounds give the
smallest and largest change in requests across every within-task
permutation of the rounds. A missing denominator gives a null rate.

## Offline study checks

Run here with the sibling paper 39 directory available. All scripts
use Python 3.13 or 3.15 and the standard library.

```sh
python3 -B -m unittest -q test_component
python3 -B verify.py --paper ../../preprints/42-claude-settings.tex --independent
```


The [protocol](protocol.md) and metadata selector were recorded in
private revision `dc34b68`. [replicate42.py](replicate42.py) rebuilds
the recorded estimates in `results.json`, including the issue bootstrap,
exclusions, sign counts, matched outcome cells and exploratory round
rotations. [report.py](report.py) computes the accounting check and
the pairing bounds in `additional.json`. The optional `--independent`
flag repeats all planned interval calculations using the standalone
script. The tests compare the mathematical bounds with explicit small
permutations. [tables.py](tables.py) regenerates the four table bodies.
The checks repeat measurement analysis. They cannot rerun the original
agent or independently establish which patch was graded.

## Provenance

[Method notes](methods.md) link the pinned runner, grader and configuration
definitions. [measurements.jsonl](measurements.jsonl) is a numeric
projection of [Mert Durukan's HalfToken dataset](https://huggingface.co/datasets/mertdurukan/halftoken-runs/tree/bb24d8824d322d53b4e2de9e6297bc777a02b251).
The [upstream license](HALFTOKEN-LICENSE.txt) accompanies these data.
The source files and programs are omitted. Task numbers are zero-based
indices in the SWE issue list or the Django screen list in `design.py`.
Prices are integer units of 10 to the minus 18 US dollars, preserving
the decimal form of each recorded floating-point estimate.

To optionally compare all selected data with the published files over
the network, use an empty local cache. Only the pinned numeric records
enter this comparison. No model calls or execution of upstream programs
are needed.

```sh
python3 -B collect.py --fetch .cache
cmp measurements.jsonl .cache/measurements.jsonl
```
