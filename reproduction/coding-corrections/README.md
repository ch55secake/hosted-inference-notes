# Coding corrections

**ch55secake** · Hosted Inference Notes · Papers 89–95 · 28 December 2026

[Open the explorer](explore.html) · [Read the 40-page volume](../../pdf/coding-corrections.pdf) · [Browse the tables](RESULTS.md) · [Evidence and limits](EVIDENCE.md)

A program reads a price of 19. The agent edits the price, then the fee. The program reads the new fee of 1 and reports that the sum is 20. The three complete versions totalled **22, 21 and 19**. This happened in three isolated OpenCode clients with the same scheduled reads.

[Paper 95](../../pdf/95-background-results.pdf) explains why a check can pass on inputs that never coexisted. In engineering sessions, 67 of 113 successful background notices arrived after another patch. Those records establish the order of events. They cannot show how often an obsolete result reached the user.

## Start here

From this directory, run the two-file demonstration and compare seven ways of attributing a result to the receiving version.

```sh
python3 -ISB editions/demo.py
python3 -ISB editions/demo.py delayed
python3 -ISB editions/score.py
python3 -ISB verify.py
```

The offline checks use Python 3.11 or newer on a Unix-like system with Bash, grep and sed. They need no model, account, client, network or Python package installation. Keep the adjacent [earlier-edits](../earlier-edits/README.md) directory for its existing parsers and test data. The verifier checks the file inventory, runs 40 tests in six programs, checks the aggregate arithmetic and regenerates both the [tables](RESULTS.md) and the [standalone explorer](explore.html) in memory. Use `--no-manifest` when deliberately editing this copy.

Open `explore.html` locally in a browser. The page works offline. The relative paper links need the checkout or archive layout. Choose a price and fee to vary the read order. The page flags simulated schedules. The tables below the example always use the 45 recorded jobs. The other views change the command, session group, measurement, alarm, review rule or pair of attempts.

## What changed our conclusions

| Study | Main observation | Practical implication |
| --- | --- | --- |
| [89 · After writing](../../pdf/89-after-writing.pdf) | In 118 Claude Opus 5.5 pairs, starting to write earlier coincided with 584 fewer calls before the write and 419 more from it onward. Just 144 net calls were strictly after a recognised adverse signal. | The time of the first write alone cannot tell us how much repair it caused. |
| [90 · Correction loops](../../pdf/90-correction-loops.pdf) | A failed check followed by another edit and a successful identical retry gave 13 windows. The part after failure receipt occupied 0.08% of summed decision time in 41 retained sessions. | This definition misses changing checks, informal corrections and work across user turns. There is little time in the identifiable windows. |
| [91 · Apparent inactivity](../../pdf/91-unchanged-state.pdf) | A broad set of flags covered 20.24% of time. Separating errors, empty decisions and patches with identical endpoints left 1.88%. Later records corroborated additions from 55 stationary patches. | A snapshot can cover the wrong directory. Verify what the snapshot represents before classifying an edit as ineffective. |
| [92 · Sleep](../../pdf/92-sleep-clocks.pdf) | Of 39 transport alarms after five minutes, 33 had power coverage. None of those 33 still crossed the threshold after excluding sleep. | Report clock coverage and awake time before estimating the value of a shorter timeout. |
| [93 · Check output](../../pdf/93-check-status.pdf) | On the standard Python suite a plain pipeline met the completion and status requirement in 6 of 16 trials. Full draining with pipefail and a capped reader each met it in 16 of 16. | Preserve the program’s exit while shortening the display. A search filter can have its own meaningful nonzero status. |
| [94 · Review timing](../../pdf/94-review-timing.pdf) | A private preview started on a 250 ms pending text row or a final label kept 83 of 91 starts. Preparing after each eligible change kept 83 of 1,170. | Prepare only reversible work. Keep the host’s normal stop and check the version again before display. |
| [95 · Background results](../../pdf/95-background-results.pdf) | Of 24 current jobs, comparing trusted read records at delivery accepted 21. It accepted none of 21 jobs with different inputs. A rule requiring no change to either input retained 12 current jobs. | Keep the original result and its version attribution separate. A missing or incomplete read record leaves the attribution unknown. |

These studies measure correctness on constructed interactions, opportunity in archived work and preparation time under specific rules. They do not demonstrate a 10% reduction in end-to-end engineering time. Several studies reuse the same decisions. Their percentages cannot be added.

## Small components to try

**Giving a short view of a check.** [window.py](checks/window.py) reads a finite program to completion, keeps a bounded prefix or suffix, merges standard output and error and returns the program’s status. The default cap is 16,384 bytes. In JSON mode `byte_cut` means the requested view itself was limited by the byte budget. Line selection can omit other output even when that flag is false.

```sh
python3 -ISB checks/window.py tail 2 --json -- /usr/bin/printf 'one\ntwo\nthree\n'
/bin/bash checks/checked-lines.bash 1 two -- /usr/bin/printf 'one\ntwo\nthree\n'
```

The [Bash helper](checks/checked-lines.bash) shows a fixed number of matching lines and treats no matches as a valid empty view. It uses an absolute program path and Bash’s per-stage statuses. Exit 125 also represents a display error, so consumers needing disjoint statuses should keep a separate error channel. It requires bounded text lines. Neither helper grants permissions, supplies a sandbox, enforces an external deadline or saves the full log. Use only already-approved, finite, noninteractive commands. Keep an ordinary log or request the full result when the omitted detail matters. The scripts never interpret commands from an archive.

**Attributing a background result.** [Pending](editions/pending.py) observes launches, successful patches and notices. Reset at uncertain boundaries. A warning that an edit intervened is the strongest inference available from this observer. [Receipt](editions/receipt.py) needs a trusted host to identify the complete inputs actually consumed, including relevant configuration, dependencies and the check definition. It compares those identities against a coherent view at the time of use. Never infer this information from a process’s free text. Withhold attribution when the evidence is incomplete. Preserve both success and failure statuses.

**Preparing a review.** [Review](answers/review.py) emits prepare, discard and ready actions tagged with a generation. The host owns invalidation, cancellation and the final check against a trusted version. The observer does no I/O. A text part can still be followed by another tool.

## Reproduce or extend the studies

The [evidence guide](EVIDENCE.md) gives the public archive pins, field event schema, sample commands, optional isolated client runs and the limits of each comparison. The measurement files in [results](results/) contain aggregate numbers or records from invented fixtures. The [checksum inventory](SHA256SUMS) covers the distributed supplement. No private events, source paths from real projects, model prompts from the archives or machine history are included.

Optional browser checks use Python Playwright with an already installed compatible browser. Both commands below ran offline with Playwright 1.64.1. Add `--screenshots DIRECTORY` to save local desktop and mobile views outside this directory.

```sh
python3 -IB viewer/test.py --engine chromium
python3 -IB viewer/test.py --engine webkit
```

Codex assisted with research, analysis and writing.
