# Incremental verification of a proposed edit

**ch55secake** · Paper 86 · 28 December 2026

[Read the paper](../../../pdf/86-incremental-checks.pdf) · [Explore the comparison](../explore.html#reuse) · [Tables](../RESULTS.md) · [All seven studies](../README.md)

A file comparison can show that a check ran on the accepted inputs. A compiler can still return an old diagnostic for an unchanged file that depends on the edited one. We reproduced a known global-scope invalidation problem in TypeScript 7.0.2, checked the same transitions on other builds, then measured earlier checking and incremental reuse on 7.1.2.

## Run the small reproduction

[The single-file example](minimal.py) needs Python 3.11 or newer and a trusted TypeScript compiler. It creates two tiny files, changes one digit, compares incremental and full checks in the same directory and removes the generated project. It never reads a project from the current directory. The four cases cover a new type error and a repair in both a global script and an imported module.

```sh
python3 -ISB minimal.py /absolute/path/to/tsc
```

For a JavaScript compiler entry point, use the following form.

```sh
python3 -ISB minimal.py /absolute/path/to/tsc.js --node /absolute/path/to/node
```

A disagreement produces exit status 1. In the observed 7.0.2 global-script cases, the old pass survives the introduction of an error and the old error survives its repair. Explicitly linked modules agree. The tested 7.1.2 build agrees in all four cases. The example is smaller than the timing fixture and requires no OpenCode installation.

The upstream [issue about global declarations](https://github.com/microsoft/typescript-go/issues/4664) and [invalidation change](https://github.com/microsoft/typescript-go/pull/4665) predate this experiment. The original report involves a dependency update. Our reproduction uses two ordinary source files and a fixed configuration. We did not bisect compiler commits. See the TypeScript documentation for [scripts and modules](https://www.typescriptlang.org/docs/handbook/2/modules.html), [incremental checks](https://www.typescriptlang.org/tsconfig/incremental.html) and [the build information file](https://www.typescriptlang.org/tsconfig/tsBuildInfoFile.html).

## Replay the published calculations

Run these commands from this directory with the sibling [client](../client/) still in its original location. Neither invokes a compiler or an agent. The complete verifier one level up covers the inventory, the browser document and all five studies.

```sh
python3 -ISB scripts/test_results.py
python3 -ISB scripts/results.py
```

| Input | Measurement |
| --- | --- |
| [matrix.jsonl](outcomes/matrix.jsonl) | 480 incremental comparisons with clean references, including relocated state on 7.1.2. Status codes, hashes of diagnostics and numbered fixture states only. |
| [service.jsonl](outcomes/service.jsonl) | 48 blocks of one pre-edit compilation and three post-edit checks. Each ordering of the three checks appears twice per setting. |
| [client.jsonl](outcomes/client.jsonl) | 384 timed OpenCode clients and 40 correctness controls with local scripted responses. |
| [results.json](outcomes/results.json) | Recomputed differences, ratios, counts, medians and operating conditions for the tables and explorer. |

### What the identifiers mean

* [The generator](scripts/base.py) numbers a state as twice its price-vector index plus its contract index. The vectors in index order are (19, 32, 55), (20, 35, 60) and (20, 35, 65). Contracts require the second and third vectors respectively. Only states 2 and 5 pass. The starting state for service and client timing is 0. State 2 is the intended result of each timed edit.
* `global` shares the price constant across scripts. `module` adds an export and an explicit import to the same two files. `minimal` selects the ES2022 library and skips checking declarations. `default` uses the compiler's default libraries and checks declarations. Compare scheduling policies within a fixed setting.
* `fresh` starts the compiler without incremental mode. `empty` enables incremental mode with no prior file. `ready` copies the completed pre-edit file into the new compiler directory. There is no persistent compiler process. The service study separately charges construction of the pre-edit file. The client comparison treats it as already available.
* `final` starts when the complete patch arguments arrive, before the application hook. `early` can start after a complete proposed source file. It still waits for the ordinary edit and a match on the accepted sources and configuration. `direct` puts prices before the guide. `reverse` sends the guide first.
* Durations use microseconds unless labelled otherwise. Positive savings favour the second of the two arms below. Percentages in JSON use parts per million. Compare sums within each cell. Do not add percentages with different denominators.

| Key | Baseline | Alternative |
| --- | --- | --- |
| `early_ready` | ready final | ready early |
| `early_fresh` | fresh final | fresh early |
| `reuse_final` | fresh final | ready final |
| `reuse_early` | fresh early | ready early |
| `early_vs_reuse` | ready final | fresh early |
| `joint` | fresh final | ready early |

[The plan](scripts/series.py) rotates four schedules. Each occupies every position and immediately precedes every other schedule once per set of four blocks. The primary contrast is `early_ready` at a 500 ms source-first gap, 12 blocks per setting. Secondary conditions have four blocks each. All rows are retained. The [analysis](scripts/results.py) recomputes both ways of decomposing the joint difference. [The tests](scripts/test_results.py) independently pair the timing rows, check the state transitions and enumerate small schedules.

## Optional new measurements

The pinned driver runs on macOS Arm with `sandbox-exec`. It requires the [earlier fixture and host controls](../EVIDENCE.md#local-client-and-compiler). The compiler-only matrix does not start OpenCode. The client series requires OpenCode 2.6.7 and the same sibling host controls as paper 85. There are no provider credentials or outside requests in the experiment.

The [package inventory](scripts/packages.json) gives the exact npm registry URLs, compressed lengths and base64 SHA-512 values for the official packages. Keep downloaded archives outside the checkout, without unpacking them. Save each as `VERSION.tgz` inside the directory named by `HIN_TS_ROOT`, for example `7.1.2.tgz`. [The compiler driver](scripts/compiler.py) reads only local files and verifies the entire package before loading selected executables and library declarations into a private temporary directory. It runs no install scripts.

For the full matrix, `HIN_COMPILER` selects the separate installed 7.0.2 build from paper 85 and `HIN_NODE` selects a trusted Node executable for TypeScript 6.0.3. We used Node 24.22.2. Only `7.1.2.tgz` is needed for the service and client timing commands. The measurement code accepts only the fixed generated price and contract inputs.

```sh
export HIN_TS_ROOT=/path/to/archives
export HIN_COMPILER=/path/to/installed/tsc
export HIN_NODE=/path/to/node
RUN_DIR="$(mktemp -d)"
python3 -ISB scripts/matrix.py > "$RUN_DIR/matrix.jsonl"
python3 -ISB scripts/measure.py smoke > "$RUN_DIR/smoke.jsonl"
nice -n 15 python3 -ISB scripts/measure.py service > "$RUN_DIR/service.jsonl"
nice -n 15 python3 -ISB scripts/measure.py client > "$RUN_DIR/client.jsonl"
python3 -ISB scripts/results.py "$RUN_DIR"
```

[The matrix](scripts/matrix.py) also accepts selected version names as arguments, such as `7.0.2 7.1.2`. The full aggregation expects all five builds in the published order. The supplementary builds cover four fixed-contract transitions per form and library. They do not supply full transition matrices. The copied-state comparison holds directory depth, compiler and libraries fixed.

[The client driver](scripts/measure.py) binds the unchanged receipt and fragment code to a different checker. The module variant also supplies one-line import and export forms throughout the generated fixture. The verified final tuple includes both source files and configuration. Independent full references are precomputed for the six states and checked against every job, including discarded results. They act as assertions. A mismatch stops the run instead of injecting a reference answer. Four warm-ups and the five separate smoke cases are outside the 424 measurements. Timing results depend on the host and scheduling. A new run should not be expected to regenerate the exact durations.

The first incremental pilot on the previously installed compiler stopped at a disagreement. We investigated in-place edits, copying and timestamps before deciding on a version and a matrix. The 7.1.2 client comparison began only after all 288 final-input checks agreed on that build. An earlier or later full compiler version may produce different diagnostics. Neither this matrix nor two equal source reads can establish correctness for an arbitrary live project.

Codex assisted with research, analysis and writing.
