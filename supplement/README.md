# Experimental supplement

Run the examples below from `supplement/` with Python 3.11 or later.
The first block works offline using the included measurements. The
scripts update adjacent result files, so use a copy to preserve your
starting point. No script sends requests to a model.

```sh
python3 -B canopy-next/measured.py
python3 -B canopy-next/replay.py
python3 -B canopy-next/diagnose.py
python3 -B canopy-next/replay.py --old
python3 -B canopy-next/summary.py
python3 -B transfer/cover.py
python3 -B transfer/votes.py
python3 -B transfer/breadth.py
python3 -B coverage.py
python3 -B witness/frontier.py
python3 -B witness/score.py
python3 -B answers-next/bill.py
```

These are replays and accounting checks. A recorded outcome can be
rescored, but a changed prompt, model or schedule can change that outcome.
All dollar amounts are in USD. Price assumptions are snapshots or
explicit scenarios in the papers, not invoices.

## What each paper uses

**01 · [Canopy](../pdf/01-canopy.pdf).** [Study notes and reproduction details](canopy-next/README.md).
The 1,350 published reviews are measured whole-change runs. The split
plans, costs and launches are simulations. [The six-file pilot](canopy/live.json)
records separate live work on a modified fixture. [The original cost
grid](canopy/frontier.json) predates the stronger control. The
[380-change sample](canopy/sizes.json) contains token counts and numeric
neighbour indices. The supplemental replay uses indexed seeds; the
first seed set survives as [aggregate results](canopy-next/initial.json).

**02 · [The second window](../pdf/02-second-window.pdf).** [Packing inputs](transfer/pack.json)
and [cover simulations](transfer/cover.json) describe the eight large
pull requests; the totals also charge the other 42. The `fused` group
uses compact source and diffs. [Citation study](transfer/study.json) uses
repository-relative limits. The [pilot topic labels](transfer/pilot.json)
and [usage](transfer/pilot-usage.json) describe six Astra workers on one
public change. The pilot did not use the model priced in the simulation.

**03 · [An expired prefix](../pdf/03-expired-prefix.pdf).**
[Model boundaries](transfer/ladder.json) and [refresh schedules](transfer/leases.json)
are estimates on the same historical workload. For the last four days,
compare `test.fable.3`, `test.cold.3` and `test.opus.3` in `leases.json`.
The [boundary](transfer/ladder.py) and [refresh](transfer/leases.py)
algorithms are included for inspection. Their original call-level inputs
are private. No reasoning transfer was observed or graded.

**04 · [A second trajectory](../pdf/04-second-trajectory.pdf).** Three sources:
[paired ProgramBench outcomes](relay/branches.json), [history costs](relay/prices.json)
and [review combinations](transfer/breadth.json). The 1,350 published
reviews from paper 01 are a subset of the 2,700 reviews here. Results
from a best-of-two selector use hidden verdicts retrospectively; a
test-by-test union is not an executable.

**05 · [The coverage ceiling](../pdf/05-coverage-ceiling.pdf).**
[Account for displaced spending](coverage.py) from the recorded SWDE,
ExtractBench and patch totals; [inspect the recovery scenarios](folio/traffic.json).
These are aggregate calculations, not a reconstruction of the extraction
programs. The published document outputs supplied the examples. The
historical measurements in papers 03–05 overlap; do not add their savings.

**06 · [One missing import](../pdf/06-missing-import.pdf).**
[Question-level indicators](witness/outcomes.json) cover three granularities,
five caps and five prefix shares. [Alternate representations](witness/narrow.json)
are paired by question. In [the cost grid](witness/frontier.json), `32`
means 32,768 source tokens and `1024-0.05` means 1,024 generated tokens
and a 5% miss rate. `different` means success in the original or the
stripped implementation view; `matched` repacks the original source
at their combined allowance. [Probe definitions](witness/probes.py),
[recorded responses and usage](witness/measurements.json) and
[field scores](witness/scores.json) describe four custom probes.
`score.py` treats conflicting non-null answers as unknown. These twelve
fields are neither independent trials nor benchmark answer scores.

**07 · [A passing patch](../pdf/07-passing-patch.pdf).**
[Paired repair analysis](answers-next/README.md) uses two archives from
Yang et al. Reprice [recorded API usage](answers-next/paired.json)
separately from [re-encoded graph experiments](answers-next/evidence.json).
The first uses developer-enriched candidate pools, the second supplied
edit locations. The task sets overlap and use different editing interfaces.
Neither estimates the accuracy of finding the locations in production.

## Optional reconstruction from upstream data

The commands below need the network. Use a new directory outside the
checkout for `DATA`. The public source archives and generated prompt
packets stay there. The probe generator only assembles input material.

```sh
DATA="$(mktemp -d)"
uv run --no-project canopy-next/harvest.py
uv run --no-project transfer/pack.py
uv run --no-project transfer/study.py
python3 -B transfer/votes.py --download
uv run --no-project witness/windows.py "$DATA/repos"
uv run --no-project witness/narrow.py "$DATA/repos"
uv run --no-project --with tiktoken==0.14.0 witness/probes.py "$DATA/repos" "$DATA/packets"
python3 -B answers-next/paired.py
uv run --no-project answers-next/evidence.py
```

Run the offline block again to refresh dependent tables. The scripts
read public records and source text; they do not run downloaded model
outputs. The ProgramBench reconstruction has a separate [input guide](relay/README.md).

## Provenance

- [IronBee notice](canopy-next/NOTICE) · [Martian and Scaling Proactive Compute notices](transfer/NOTICE).
  The latter also covers the SWE-QA-Pro location work in `witness/`.
- [ProgramBench analysis and attribution](relay/README.md) · [Beyond Localization notice](answers-next/NOTICE).
- Paper 05 links to the original [SWDE split](https://huggingface.co/datasets/Vikrantkhedkar/swde-extraction),
  [ExtractBench](https://huggingface.co/datasets/llamaindex/ExtractBench-results)
  and [Pro](https://huggingface.co/datasets/llamaindex/ExtractBenchPro-results) results.
  Original datasets and repositories retain their respective terms.
