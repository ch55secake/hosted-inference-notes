# Batching file reads from coding agents

Working paper 38 asks what an application-level batch of file ranges
adds when a service can already send whole files together. The two
jobs used Claude Code 2.1.354 on Terminal-Bench 4.1.0. All comparisons
retain every original logical tool call. The trajectories do not report
how many file-service requests the original hosts dispatched. If reads
are in-process or already combined, backend savings can be zero.

| Evaluation counts | Sonnet 5.6 | Opus 5.6 |
|---|---:|---:|
| Supported tasks | 40 | 39 |
| Recorded Read calls | 1,952 | 1,118 |
| Requests avoided versus one per Read | 377 | 25 |
| Increment versus whole-file batching | 106 | 8 |
| Increment versus whole files plus ranges by path | 20 | 0 |
| Loads avoided versus the same vector with independent loads | 86 | 8 |

The planned Sonnet increment over whole files is 5.43 requests per
100 Reads. On all tools the scale is 0.64 backend requests per 100
logical calls. The smaller increment beyond grouping ranges by path is
0.12 per 100 logical calls. No reduction in model requests, prompts,
tool results or actual deployment time is inferred.

## Use the adapter

Run `python3 -B example.py` here. It uses only three synthetic reads and
an in-memory immutable map. [vectors.py](vectors.py) has no filesystem,
network or process API. In an existing runner, supply only a group of
already independent text requests from one step. Each `Read` has a
distinct logical key and a normalized absolute path, optionally a
positive one-based offset and positive limit up to 2,000 rows. The
caller supplies the snapshot and the policy. `dispatch` calls
`send(group, share)` once per group and restores the original order.
The sample calls `serve` directly. A separate service would transmit the
logical items, the operation mode, and a reference to the verified
snapshot and policy. The host must defend that boundary.

Each invocation of `serve` checks **every logical request** before any
loads. Its `load` callback supplies a bounded, authorized text file
with LF separators. When sharing, the service can load each authorized
path once, split into rows and select every range for that path. A
response carries one item per distinct argument tuple. The caller
rejects missing keys, conflicting rows and lengths, and unsupported
shapes, and can restore a separate numbered tool result and ATIF
representation for each logical ID. The 4 MiB limit is on the compact
encoded service response. It does not cap allocation of source files.

The host must supply a stable snapshot including alias resolution,
resource limits, a single applicable security context, and ordinary
per-call audit and editor bookkeeping. A filename or modification time
alone is insufficient. Keep ordinary handling for permission prompts,
mutations, hooks that can alter state, access to only part of a file,
special formats or any uncontrolled effects. The adapter raises on
failure. Handle denied requests under the original policy and preserve
all errors. A production service may choose separate fallback only
where safe. Combining calls is useful only for a client that actually
controls its service interface. This is an application method. It
does not require JSON-RPC batch support or modify Claude Code.

## Local checks

Use Python 3.13 with assertions on and only its standard library.
Start here with the sibling research-frontier and research-sleep
directories in place. Supply the manuscript location if it differs.

```sh
python3 -B -m unittest
python3 -B verify.py --paper ../../preprints/38-batched-reads.tex
python3 -B example.py
```

The 16 tests cover duplicate requests, line conventions, Unicode,
partial views, permission failure, stale or conflicting rows, rejected
packets, checksum-independent arithmetic and the post hoc optimization.
The verifier checks both local manifests, numeric data types, formulas
and denominators, the example, benchmark ordering and individual
methods' observed request and load counts. It checks five tables and a
figure if given the paper. No raw trajectory data are distributed.
Aggregate ledgers alone cannot re-evaluate individual archive decisions
or recompute task resampling.

To repeat the extraction, follow the shared
[trial provenance](../research-claude-bench/README.md) and set `TB`
to a private cache root containing the ATIF tree. Recheck using

```sh
python3 -B verify.py --root "$TB" --paper ../../preprints/38-batched-reads.tex
```

This compares all input digests, reruns both split summaries and paired
resampling, repeats the development screen, and verifies the post hoc
optimization by direct enumeration. No code can be passed from the
archive to the host experiment. The parser ignores messages and
reasoning and opens only class 4 Sonnet and Opus trajectories from
the fixed 51 tasks, including failures. No grades enter selection or
measurement beyond validation of the shared input ledger.

## Reading the records

* The [protocol](protocol.md) was fixed in private revision 13338e5.
  The prior studies used these jobs for other measurements. The
  [implementation manifest](implementation.sha256) in 8891a68 fixes
  the extraction code, tests, independent synthetic benchmark and timing
  pairs, [development summary](dev.json) and [initial screen](screen.json)
  before the [test replay](test.json). The [inputs](inputs.sha256)
  identify the task split, classification, raw byte digests and guards.
* The initial screen asks only whether one immediately preceding result
  contains every nonblank line as a substring somewhere. It neither
  checks a path nor proves any reusable response. It led us to consider
  same-step groups. No evaluation screen was run.
* `cases` includes all supported trials and all calls in them. A step
  with just one Read is a singleton even if it has other tools. Mixed
  steps here have at least two Reads and another tool. Every other
  pure multi-read step is checked for session exclusions, then argument
  eligibility. The main `width` blocks use consecutive packets.
  `exact` combines exact argument repeats. `whole` combines whole-file
  reads, `path` also groups explicit ranges by path, `vector` combines all
  eligible items and `shared` also reuses a path's load. Every combined
  request must restore all archived receipts. On rejection debit a failed
  request and its attempted loads, then individual dispatch. A packet
  tail of length one counts as an ordinary separate request.
* `paired` reports net differences at width eight over the original Read
  and tool counts. Confidence ranges describe whole-task resampling,
  with no independence assumption about sibling calls. The sensitivity
  omits any trial with recorded background Bash indicators.
* [overfetch.py](overfetch.py) and [overfetch.json](overfetch.json)
  are post hoc. A simpler host can repack whole reads and identical
  paths anywhere in the step. For remaining paths it can upgrade to
  whole-file transfer or send the original distinct ranges grouped
  eight at a time by path. It sees lengths in advance, has full access
  and ignores the byte cap. The dynamic program minimizes extra
  distinct row positions under the vector's request cap per step.
  It counts rows using the service's final-empty-row convention.
  The result applies only to these methods. It does not estimate extra
  bytes, token use or feasibility of reading the full file. Every
  eligible step in this sample had the required consistent row counts.
  Unidentified steps would be reported separately and omitted.

## Authored local experiment

[bench.py](bench.py) accepts no inputs. It creates its own synthetic
files under a temporary directory here. Persistent socket pairs stay
within one process. Four independent lanes and a separate four-worker
pool represent bounded client or server concurrency. Six workloads,
ten methods, four warm-up blocks and 48 measured blocks per workload
give 2,880 measured sets of eight reads each. The reference host used
CPython 3.13.15 on Apple M5 Pro, macOS 27.2.1. The tests include a
2 ms delay on one file and a 1 ms delay on all files, separately.
Requested and realized delays may differ.

```sh
python3 -B host.py
python3 -B bench.py
```

The first command recomputes [host.json](host.json) from the published
[timing pairs](timing.json). The second produces fresh observations
on standard output. Each timing block stores shuffled method indices
and then measurements in canonical order from `bench.MODES`. Each
measurement holds nanoseconds until any result, the first requested
result and all results, then actual service requests, source opens
and wire bytes. The first two in-process methods have no transport.
Paired differences are the named method minus the shared-load vector,
with positive values favoring the latter. The 5th and 95th percentiles
use ordered positions 3 and 46 of 48. No timing extrapolation to the
agent jobs is made.
