# Optional controlled OpenCode experiments

These are the generated test fixtures for papers 69, 71, 73 and 78. The default [verification program](../verify.py) does not launch the client. The files here are research code for a preconfigured macOS machine. They are separate from a normal user session.

The controls check for an OpenCode 2.6.7 binary whose SHA-256 is `c9590fb67689521185e5f7d640c34ac40a7bde4a4cd5bc11aefb5c73d78e2edc`. They require macOS `/usr/bin/sandbox-exec`, the [local profile](localhost.sb), a writable temporary directory and a working loopback interface. Binary pinning, isolated home, disabled model fetch, generated files and loopback confinement are part of the experiment. A substitute provider or ordinary profile would invalidate it. The supplied literal key is an inert test value. No credentials are required.

Run from the supplement directory containing `host/`. The following programs start disposable instances of the client with a scripted local receiver.

```sh
python3 -ISB host/validate.py
python3 -ISB host/test_bridge.py
python3 -ISB host/test_schema.py
python3 -ISB host/pages_native.py
```

The first three exercise nested native operations, an action bridge and an output-schema failure. The schema control intentionally produces reported failures and checks the bytes after each operation. The last compares native displays against the file page model.

The next programs also require the local tokenizer library and verified dictionary described in the [main guide](../README.md).

```sh
python3 -IB host/readiness.py "$RANKS"
python3 -IB host/early.py "$RANKS"
python3 -IB host/history_cost.py "$RANKS"
python3 -IB host/test_observer.py "$RANKS"
```

To reproduce the later boundary comparison, supply a local ranks file and a compatible Node.js executable. No Python tokenizer package is required for this last program.

```sh
python3 -ISB host/test_boundaries.py "$RANKS" --node node
```

It runs six plain controls and 12 instrumented versions. The file importer receives only a temporary export made by this program. It backdates the invented primer timestamps in that export. The machine clock is untouched. The two intentional route mismatches do not participate in the offline export comparison. If `--node` is omitted, only the in-client comparison runs and the `replay` field is zero. The preflight callback is tested with the regular clock values and a generated system record, a throwing reporter, and cases with no local vocabulary in the profile.

The comparisons measure timing relative to local hooks and request receipt. Races, allocation and clock measurements vary. The initial path-mismatch control is preserved in [observer-initial.json](../aggregate/observer-initial.json). The final [paired comparison](../aggregate/observer.json) reuses the same disposable root for each pair. Check the known route and planned refusal cases as well as request bytes. The scripts do not test an installed extension, a real account or an inference provider.
