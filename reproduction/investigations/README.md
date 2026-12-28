# Coding investigations

**ch55secake** · Hosted Inference Notes · Papers 79–81 · 28 December 2026

[Open the results explorer](explore.html) · [Read the volume](../../pdf/investigations.pdf) · [Evidence and limits](EVIDENCE.md)

Download the directory and open `explore.html` in a browser. It works offline. Keep the checkout layout for the links to papers. All three views use the same published numbers.

| Question | Finding | What to try |
| --- | --- | --- |
| [How early can a repair pass?](../../pdf/79-early-repairs.pdf) | Six of 22 longer investigations had a passing answer using numbered search hits alone. Two short controls also passed. | Let an agent offer a small, verifiable change immediately. Keep the ordinary search and test path. |
| [When does a conditional lookup help?](../../pdf/80-conditional-lookups.pdf) | A configuration-driven reader used 84 requests across 28 scripted tasks, compared with 112 serially and 84 in parallel. On short two- and four-file tasks the parallel requests carried fewer bytes. | Compare against parallel reads when a small result selects one of several large files. |
| [Can the intended lines survive delivery?](../../pdf/81-patch-placement.pdf) | In a real client, bare reconstructions matched 63 of 92 historical destinations. Adaptive adjacent context matched all 92. A fixed margin also matched all 92, but failed on a separate Go proposal. | Preserve the intended row and file version. Verify the output of a dry run before applying a text patch. |

These comparisons establish no general 10% improvement in end-to-end inference or time. The opportunities can overlap. No new hosted benchmark jobs were run for these papers.

## Reproduce the offline results

Use Python 3.11 or later with assertions enabled. Run the following from this directory. The commands need only the standard library.

```sh
python3 -ISB verify.py
python3 -ISB example.py
python3 -ISB replay.py
python3 -ISB report.py
```

* [verify.py](verify.py) checks the file inventory, recomputes the tables and explorer, tests the algorithms and compares the symbolic replay with the client counts. Pass `--no-manifest` in a deliberately edited copy.
* [example.py](example.py) runs one fictional five-line example. Two renderings would update the wrong row. A visible earlier line resolves it. A later version change causes refusal. It never writes a patch.
* [replay.py](replay.py) reconstructs the placement experiment using [numeric row classes](results/symbols.json). It checks sizes and outcomes for 23 proposals and 92 earlier destinations, including two visibility checkpoints on the latter.
* [report.py](report.py) recomputes [the published tables](results/tables.json). [explorer.py](explorer.py) prints the complete HTML. Both use only the files in this supplement.

The default verifier never launches OpenCode, reads a session database, executes a patch, downloads a dependency or contacts a provider. It cannot recreate model deliberation, independently grade the withheld packages or recover private evidence from aggregates.

## Optional local client exercises

The scripts require macOS, `sandbox-exec`, the [study 69 host controls](../agent-actions/host/probe.py) in the sibling directory and the pinned OpenCode 2.6.7 binary. They verify its SHA-256 digest `c9590fb67689521185e5f7d640c34ac40a7bde4a4cd5bc11aefb5c73d78e2edc`. Each run uses a disposable project, a temporary profile and a local scripted HTTP receiver with an inert key. The model label selects the native tool schema. There is no model behind the receiver. No real credentials or existing project files are needed.

```sh
python3 -ISB client/experiment.py smoke
python3 -ISB client/experiment.py negative
python3 -ISB client/experiment.py
python3 -ISB client/crossover.py
python3 -ISB client/schema.py
python3 -ISB client/placement.py smoke
python3 -ISB client/placement.py all
```

The [lookup comparison](client/experiment.py) uses [a fixture-specific plugin](client/server.ts) in the conditional arm only. The full comparison prints one JSON record per configuration, each covering three isolated runs. The negative controls are separate.

The [crossover test](client/crossover.py) runs 29 further configurations in four conditions. The [schema control](client/schema.py) reruns 29 pairs, checking that only the advertised tool and the generated temporary roots change. Pass `smoke` to either for its first case. Compare the outputs with the two arrays in [the follow-up results](results/crossover.json).

The [placement replay](client/placement.py) uses ordinary patch calls on generated ASCII files. Its short run covers P06. The complete run starts 281 isolated clients. For functional checks, compare with [these placement counts](results/symbolic_client.json) and [these lookup results](results/client.json). Do not install the fixture plugin into a normal editing profile.

## Optional browser checks

With an existing Python Playwright installation and a compatible browser, run either command. Add `--browser` followed by the executable path to select an installed browser. The test uses an offline browser context.

```sh
python3 -IB viewer/test.py --engine chromium
python3 -IB viewer/test.py --engine webkit
```

The [evidence guide](EVIDENCE.md) maps measurements to files, records the ordering of the experiments and describes the extra Go and Rust checks.

Codex assisted with research, analysis and writing.
