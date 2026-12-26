# Paper 23. When can a coding agent reuse a file view?

A host can sometimes serve a file range from earlier numbered lines and
leave the agent's tool response unchanged. The main cost counted here is
one ordinary host content load per successful hit. No model calls, tool
requests, returned bytes or tokens are removed.

| Rule on earlier views of the same version | Minimum reads saved | Maximum reads saved |
| --- | ---: | ---: |
| Identical finite endpoints | 7 | 578 |
| Also project complete whole views | 192 | 3,611 |
| Any one containing interval | 415 | 7,108 |
| All lines covered, possibly across views | 423 | 7,412 |
| Gain over identical endpoints | 416 | 6,844 |
| Gain over whole views plus identical endpoints | 219 | 3,963 |
| Gain over any single containing interval | 8 | 309 |

The denominator is **45,593** positive finite requests on 4,701 evaluation
issues, including errors and first reads. The table optimizes each row
separately. Both policies in a difference always use the same generation
changes. For example, subtracting the two highest counts in the last
comparison would give 304, below the true maximum paired difference of
309. A cache clearing only on same-path editor writes would predict 34
wrong responses in 8,037 attempts, including two errors hidden by apparently
available text.

The [dated plan](protocol.md) preceded the evaluation of this endpoint.
The [digest](protocol.sha256) refers to the plan alone. Earlier papers
had already used these histories. Development counts in the plan predate
the extra invalidation on unsupported responses. Applying the planned
rules gives 164–2,616 hits on 16,515 development requests.

## Reproduce without the archive

Run here with assertions enabled. The first command needs Python 3.11+
and only the standard library. It verifies the protocol, all recorded
counts, every segment's extremal scores against exhaustive enumeration,
the sensitivity curve, and all synthetic cases. It also checks that both
ledgers contain lists and integers only.

```sh
python3 -E -s -S -B -m unittest discover
```

The next command recomputes the 10,000 paired whole-repository bootstrap
draws and all summaries from the two numerical ledgers. It uses the
pinned Python 3.12+ dependencies declared in [reproduce.py](reproduce.py).
Omit `--offline` if those packages have yet to be installed in the uv cache.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
uv run --offline --no-project reproduce.py
```

The two 95% percentile ranges that determine the planned decisions are
[0.812%, 1.022%] for the minimum gain over identical arguments and
[0.583%, 0.771%] for the maximum gain over one containing view. Each draw
pools numerator and denominator across the sampled repositories. These
intervals describe repository variation under the specified model. They
do not resolve which file versions were present.

## Reproduce from the public records

The source is Trofimova et al., [OpenHands trajectories with
Qwen3-Coder-480B-A35B-Instruct](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories),
Nebius, 2025, revision `35455389ab51bf5e2306bfd436ef72d0f98bf882`,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The two derived
ledgers retain only integer summaries and interval metadata. No original
paths, identifiers, commands or source lines are distributed. No archived
code is executed. The filters, sampling rules and assumptions are in the
[protocol](protocol.md).

Use the `dev.parquet` and `test.parquet` from the [paper 14 input
selector](../research-toolrounds/inputs.py). To obtain them from scratch,
run the first two lines below in this directory with network access and
several GB of space. The selector checks the public archive's digest and
also downloads paper 14's model and tool metadata. With both parquet files
already available, use only the last command with `DATA` set to their
directory. It checks each serialized ledger record, independently
re-extracts the interval information and comparisons from the original
bytes, and repeats the resampling. The checks run in memory without
overwriting the recorded results.

```sh
DATA="$(mktemp -d)"
uv run --no-project ../research-toolrounds/inputs.py "$DATA" --parts main
uv run --offline --no-project reproduce.py "$DATA"
```

## File guide

* [archive.py](archive.py) pairs messages by adjacency, tool and ID.
  A successful view supplies complete numbered rows. The request and
  earlier state determine all candidates before observing each receipt.
  [crosscheck.py](crosscheck.py) independently copies earlier numbered
  bytes, including tabs, and scores every potential suffix. See
  [crosscheck.json](crosscheck.json) for the exclusion counts.
* [dev.jsonl](dev.jsonl) and [test.jsonl](test.jsonl) have one JSON array
  per issue. Fields are repository ordinal, global issue ordinal,
  counts in the order of `archive.COUNTS`, and per-path segments in order
  of first eligible observation. Repository and issue order follow their
  SHA-256 digests. Each observation is
  `[gap, first, last, kind, floor, bytes, nonblank]`. A gap permits a
  cut before this observation. Inclusive line numbers start at one.
  Kinds 1, 2 and 3 mean finite, whole and through-end. The floor is one
  plus the last incompatible zero-based index, or zero. The byte count
  includes the header. The last flag records a non-whitespace payload.
* [intervals.py](intervals.py) scores compatible partitions.
  [report.py](report.py) computes [dev.json](dev.json) and
  [test.json](test.json). Prefixes `min` and `max` are extremal feasible
  totals. The `flush` control cuts at every possible gap. It minimizes
  absolute coverage. A difference may have a different minimizing history.
  Use `uv run --offline --no-project report.py test.jsonl new.json` to
  generate a separate copy of the test report.
* [audit.py](audit.py) enumerates all gap subsets within each segment.
  It separately minimizes cut count per target loss as a check on the
  full budget curve. [audit.json](audit.json) contains a numerical example
  where 30–50 matches a prior whole view but changes elsewhere preclude
  the hit. The independent parser verifies all 61,031 retained observations.
  `python3 -B audit.py dev.jsonl test.jsonl` prints the recorded audit.
* [versioned.py](versioned.py) tests the four hosts on invented text.
  `python3 -B versioned.py` prints [synthetic.json](synthetic.json).
  The store owns version numbers, serializes operations, tracks alias
  changes, and checks the requesting principal and display policy.
  Tests span 27,000 fixed and 2,025 changing sequences per policy.
  [test_reread.py](test_reread.py) includes 2,048 short artificial traces,
  even contradictions, and additional boundary cases.

## Interpretation and exploratory results

A change can occur after any intervening non-view action, independently
per path. Hard resets on editor writes to that path and unsupported views
start separate segments. No unobserved write is allowed within a run
of views. Actual generations are missing. With arbitrary background
writers the lower bound is zero. A deployed host needs fresh authorization,
a strong version bound to the resolved object and representation, and
synchronization across checking and use. The synthetic store supplies
these directly. The archive establishes none of them. An ordinary file
whose version must itself be computed by reading the content may offer
no saving.

After the primary scoring we added two descriptive checks to the
enumeration. Keeping only the latest view per path, replacing it even
on a hit, saves 307–3,819 reads. Keeping older containing intervals adds
108–3,289 under common histories. In [audit.json](audit.json),
`older_minus_combining` compares this increment with the gain from
combining rows. Its bounds cross zero. The other check optimizes the
increment divided by all Union hits using a shared partition. For
combining views beyond Single the share ranges from 8/7,015 to 285/755.
Neither check enters the planned thresholds.
