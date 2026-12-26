# Offline checks for papers 01–12

From `supplement/`, use Python 3.11 or later.

```sh
python3 -E -s -S -B verify_earlier.py
```

The helper runs the 14 offline commands through paper 12 in the [supplement
README](README.md). It copies only the named analysis scripts and required
inputs into a temporary directory. The expected result files stay in the
supplement. Each dependent analysis reads the newly generated results. A
missing output or failed comparison stops verification with a nonzero status.
The checks need no network, third-party packages, model calls or execution
of archived task programs.

## Recomputed outputs

| Papers | What the verifier compares |
|---|---|
| 01 | Measured reviews, two simulations, diagnostics and summary in `canopy-next/` |
| 02, 04 | `transfer/cover.json`, `panels.json` and `breadth.json` |
| 05, 07 | The printed coverage and billing reports at their published precision |
| 06 | `witness/frontier.json` and `scores.json` |
| 11 | `research-mechanisms/results.json` from four recorded ledgers |
| 12 | The included arithmetic checks for two workload slices and exhaustive short-chain checks over 107,402 cases and 1,640,186 choices of retained waits |

All 11 regenerated JSON files are checked recursively. Keys, list order,
integer counts, strings, booleans and nulls must match exactly. Floating
point estimates use `math.isclose` with absolute tolerance `1e-9` and
relative tolerance `1e-11`. Three printed reports are compared line by line.

## Consistency checks on saved tables

- **03–05** reconcile 182 route costs, the training and test subtotals
  for 96 refresh settings, selected held-out estimates, nine paired
  project/time cells and savings across 16 recovery scenarios.
  Independently rounded money columns allow half a final displayed unit
  per component and total.
- **08** pools sender and receiver counts and checks paired differences,
  20 continuation cost rows, 50 whole-task policy prices and budget
  grids. The cost analysis uses 397 complete records out of 399 aligned
  observations and 227 out of 228 in the unresolved subset.
- **09** checks equal source exposure, individual scores in the 12-task
  experiment, the 24-task aggregate results, draft-pair counts and reader
  charges. Two incomplete attempts in the earlier date-library pilot
  remain unpriced.
- **10** checks paired repair totals, 44 pricing rows, the shared
  measurements with paper 07, budget arithmetic and the Gemini run-pair
  averages.

These checks establish reproducibility of the specified calculations and
internal agreement of selected totals. Private traces, original model
responses, per-task outcomes absent from the supplement and confidence
intervals derived from missing observations cannot be recovered this way.
