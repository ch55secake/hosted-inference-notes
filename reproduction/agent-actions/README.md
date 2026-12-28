# Agent actions

**ch55secake** · Hosted Inference Notes · Papers 65–78 · 28 December 2026

[Interactive results](explore.html) · [Evidence index](EVIDENCE.md) · [Numerical replay](public/README.md)

Open `explore.html` from an extracted copy in a browser. The controls and charts work without a server. The PDF links expect the original directory layout. The code here covers the quantitative analyses, demonstrations, controls and optional client experiments. It contains no private workstation logs or account settings.

## What is useful today?

* **Try a warning without a dictionary.** [The small observer and local report](grouping/README.md) use six source modules totaling 13,403 bytes in the client. The optional fitted rule and conservative history checks caught 519 of 734 large inputs across 11,077 earlier decisions, with 13 false alarms. Full counting caught 528 with 12. The client comparison preserved all 84 paired request bodies. Use the replay to compare warning policies before integrating anything.
* **Estimate the next input.** [The observer](grouping/observer.mjs) produces a numeric estimate after a compatible tool result. A guarded OpenCode 2.6.7 experiment delivered it before dispatch without changing any of 88 paired request bodies. The [whole-session rules](grouping/risk.py) include compaction and long returns. Their broader coverage comes from retrospective data. Study 73 tested immediate continuations in the client. Study 78 also exercised compaction and imported, backdated returns.
* **Check an old line before using it.** [The correspondence code](lineage/correspond.py) distinguishes forced pairs from ambiguous ones. It offers evidence about matching rows. It cannot identify meaning, real edit history or whether a pending action remains appropriate.
* **Put the timing on your own data.** The [clock tools](waits/README.md) can read a supported OpenCode export locally. On the comparison sessions, letting every admitted tool finish up to 30 seconds sooner projects at most 8.41% less decision time. A one-interval advance on recognized direct watches reaches only 0.92%.
* **Measure the limits.** At full adoption a free-form action representation projects 11.11% less generation and 4.13% less summed decision time under a proportional replay. The limited implementation covers about 0.19%. Longer retention has opposite modeled effects in two public Claude Code submissions. The evidence establishes no general 10% gain in inference or end-to-end time.

## Offline checks

From this directory, use Python 3.11 or later with assertions enabled.

```sh
python3 -ISB verify.py
```

The command verifies the inventory, checks calculations in the released tables, regenerates the explorer in memory, reruns the public edit analysis and executes synthetic, randomized and exhaustive tests. It does not call a model, start OpenCode or run any command from a session. Use `--no-manifest` for a deliberately edited working copy. For optional comparisons use the relevant commands below.

```sh
python3 -ISB verify.py --git
python3 -ISB verify.py --wire
python3 -ISB verify.py --node node
python3 -IB verify.py --node node --ranks "$RANKS"
```

* `--git` adds `git merge-file` in a temporary directory. The recorded runs used Git 2.54.0 and a separate replay used 2.55.0. Other versions may differ in their diff heuristics.
* `--wire` requires Python 3.14 or later with `compression.zstd`. The file-service tests always check round trips. Compressed byte counts can depend on the library.
* The JavaScript controls used Node 24.22.2. `--ranks` additionally requires Python with `tiktoken==0.12.0` installed and an already available ordinary `o200k_base` ranks file. Set `RANKS` to that local file. Its SHA-256 must be `446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d`. No ranks are distributed or downloaded. The JavaScript counter follows the split rule credited in [the license](grouping/LICENSE-tiktoken.txt).
* With an existing Playwright environment and browser, run `python3 -IB explorer/test.py --engine chromium` or `--engine webkit`. Add `--browser /absolute/path` for a separately installed compatible executable. The test uses an offline browser context and checks both compact and wide layouts. Use `python3 -ISB explorer/build.py --check` to verify just the generated HTML.

## Two constructed OpenCode examples

```sh
python3 -IB grouping/audit.py "$RANKS" < grouping/example.jsonl
python3 -IB grouping/forecast.py "$RANKS" --steps < grouping/forecast-example.jsonl
```

The audit example has two eligible decisions with 85 total output units. The forecast example reports 61 units of growth, a 1,061-unit next prompt and a standard fresh estimate of 64. Use one ordered, supported run per input to the forecast. A terminal reader may receive the step after the next request is already on the wire. The examples exercise accounting only.

[The in-client adapter](grouping/meter.ts) is source for a controlled integration. It requires a known model, provider and variant, fresh chronological context, a local count function and a bounded reporting function. Withhold estimates when the route, dispatch state or session is uncertain. Do not skip checks or truncate the model's input based on the estimated counts. No code registers itself in a user's client.

[An isolated test guide](host/README.md) describes the optional macOS controls with an inert loopback receiver. These are separate from `verify.py`. [The clock calculator](retention/window_cost.py) consumes arrays of numbers and uses a declared counterfactual tariff. The longer [numerical comparison](public/README.md) also covers task weighting, different change rules and uncertain start times.

## Reading the archive

The standalone distribution includes the fourteen article sources, PDF build instructions and the combined PDF in `papers/`. The repository keeps articles as PDFs in its top-level `pdf/` directory. The [evidence index](EVIDENCE.md) identifies which claims can be recomputed from public or synthetic inputs. It also distinguishes prior live attempts, historical inference counters, constructed fixtures and projections.

Codex assisted with research, analysis and writing.
