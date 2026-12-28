# Earlier edits

**ch55secake** · Hosted Inference Notes · Papers 82–88 · 28 December 2026

[Explore the results](explore.html) · [Read the seven papers](../../pdf/earlier-edits.pdf) · [Browse the tables](RESULTS.md) · [Evidence and limits](EVIDENCE.md)

A client can sometimes recognise that an answer has begun. A [small reversible observer](phase/README.md) can prepare a review while the host continues to determine when the work is complete. A checker can start on a complete file while the rest of an edit arrives. It can return a useful result if the final inputs match. Starting a second model to guess the edit had a much weaker case in these samples.

| Study | What we measured | Decision |
| --- | --- | --- |
| [82 · Before the edit](../../pdf/82-earlier-edits.pdf) | Across 45 engineering sessions, deleting later native inspections before patches would remove 1.00% of recorded decision time. One project supplies 160 of 177 positions. | Measure whole decisions and keep the first inspection. Count a duplicate edit against any savings. |
| [83 · Visible evidence](../../pdf/83-enough-code.pdf) | A rule based on the conversation so far triggered 61 times. One trigger had both the original text of a passing alternative and another inspection left. | Forecasting the next write and recognising sufficient evidence require separate tests. |
| [84 · First-write bias](../../pdf/84-first-write.pdf) | Sorting unchanged runs by random positions produced apparent median savings of 3.74% and 6.10% in calls per success. | Randomise the intervention before measuring its effect. |
| [85 · Streamed checks](../../pdf/85-streamed-checks.pdf) | Across two local OpenCode trials with a controlled 500 ms gap, the primary setup saved 2.57% and 1.86% of the interval to the next request. A heavier check saved 18.71% and 19.98%. | Test a fixed, isolated check only when its inputs arrive early and the check is already required. Recheck on any mismatch. |
| [86 · Reusing compiler work](../../pdf/86-incremental-checks.pdf) | In a two-file project, 24 of 144 incremental checks on TypeScript 7.0.2 disagreed with a fresh check. All 288 comparisons on 7.1.2 matched. | Check the compiler’s invalidation behaviour with known pass-to-fail and fail-to-pass transitions before trusting reused results. |
| [87 · Patch previews](../../pdf/87-patch-previews.pdf) | Of 774 supported submissions, 166 had every file section available in earlier observations. Combining the latest changes per path matched 164. | Count the cost of 1,305 assessable checks for those 164 matches. An earlier view of a file can be incomplete or stale. |
| [88 · Answer phase](../../pdf/88-answer-phase.pdf) | In 8,972 additional Astra decisions, scanning successive labels before a tool found 330 of 330 reports with one extra signal on an error. Text alone produced 540 false signals. | Use the [observer](phase/observer.py) for a provisional preview only. Wait for the ordinary host stop before treating an answer as complete. |

The timing comparisons used generated files, real local clients and compilers, and scripted replies. They establish scheduling effects in these fixtures. Task-wide savings in ordinary work remain unmeasured. No extra hosted inference was purchased or run for these studies.

## Start here

Download this directory and open `explore.html` in a browser. It works offline. Retain the checkout layout for the paper links. The [tables](RESULTS.md) give a readable alternative on GitHub.

Run the following from this directory with Python 3.11 or newer. The default checks need only the standard library.

```sh
python3 -ISB verify.py
python3 -ISB phase/demo.py
python3 -ISB preview/example.py
python3 -ISB example.py
python3 -ISB report.py
python3 -ISB client/summarize.py outcomes/wire.jsonl
```

[The verifier](verify.py) checks the published inventory, runs eight test files, independently checks the timing comparisons and regenerates the Markdown tables and HTML. It starts no client, compiler, network service or model. In an intentionally edited copy, `--no-manifest` omits the inventory check. The [four-decision example](example.py) demonstrates how the same milliseconds can be counted twice.

| Material | Included | Additional input for a new run |
| --- | --- | --- |
| [Engineering accounting](core/observe.py) | Algorithms, pooled measurements, generated example | An ordered local export for each session |
| [Longtail-SWE replay](transfer/reproduce.py) | Event reader, checker, model fit, pairing and alternative parser | Two pinned public Parquet files and PyArrow |
| [Terminal-Bench replay](terminal/replay.py) | Task filters, input fingerprints, observation reader and aggregation | Local public job and phase metadata and the pinned trajectory archive |
| [Client comparison](client/experiment.py) | Fixture, checker, trial server, replay and 420 measured client records | For new timings, the same two binaries on macOS and the sibling host controls |
| [Incremental check comparison](reuse/README.md) | 480 compiler comparisons, 48 service blocks, 424 client records and a [small reproduction](reuse/minimal.py) | An installed TypeScript compiler for the small example. The complete comparison uses the pinned builds and client. |
| [Patch previews](preview/README.md) | Exact and combined candidate checks, a raw-position audit and tracked revision analysis | The two pinned public inputs or local ordered exports for the separate version analysis |
| [Answer phase](phase/README.md) | Aggregate phase counts, observer and 86 controlled clients including the independent row check | Local category-only projections or the pinned OpenCode build for new client exercises |

[Source instructions](EVIDENCE.md) give the exact inputs, hashes, schemas and exclusions. Private session exports, downloaded third-party histories and account files are absent.

## Repeat a client trial

Only the optional live client test needs macOS with `sandbox-exec`, the sibling `reproduction/agent-actions/host` directory, OpenCode 2.6.7 on `PATH` and the native TypeScript 7.0.2 compiler with its matching library definitions. See [the binary checks](EVIDENCE.md#local-client-and-compiler). Keep captures outside the supplement.

```sh
export HIN_COMPILER=/absolute/path/to/tsc
python3 -ISB client/wire.py minimal direct 500 early
RUN_DIR="$(mktemp -d)"
python3 -ISB client/experiment.py > "$RUN_DIR/run.jsonl"
python3 -ISB client/summarize.py "$RUN_DIR/run.jsonl"
```

The single trial runs first. The full experiment launches three warm-up sessions and 210 measured sessions. Run it twice for the two-series design. It uses a temporary profile, generated project and loopback server with an inert key. The model name selects the tool schema. No model runs behind this endpoint. Never install the fixture plugin in a working profile. The code accepts only the tiny fixed workload and is unsuitable for executing project-defined checks.

## Optional browser tests

With Python Playwright and an installed browser, run either command. Add `--browser` and the compatible executable path to select an existing installation. The test creates an offline browser context.

```sh
python3 -IB viewer/test.py --engine chromium
python3 -IB viewer/test.py --engine webkit
```

[Explorer source](explorer.py) · [Chart logic](viewer/app.js) · [File inventory](SHA256SUMS)

Codex assisted with research, analysis and writing.
