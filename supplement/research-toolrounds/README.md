# Line addresses and read costs in coding agents

This supplement checks the line numbers a clipped editor view would
supply on public source snapshots, the cost of printing a line number
beside every row, and the frequency of a particular retry after an
end-of-file (EOF) error. All measurements here use archived interactions
or deterministic checks. The separate SDK and model experiments use
the matched-view ledger reconstructed below.

| Question | Comparison | Main result on the test split |
|---|---|---|
| Can every complete visible row be addressed by its label? | OpenHands SDK 1.73.1 rule vs corrected labels | 295,963 vs 583,449 correct out of 583,449 |
| Does left padding matter? | Same historical views, with or without padding | 8,115,492 fewer tokens in 62,632 wrapped responses, on each of two tokenizers |
| How often does a model retry an oversized end exactly? | Verified adjacent retry within a 1,024-token cap | 1,849 of 2,138 errors, or 0.617% of all assistant turns |

Each result has its own baseline. The token and retry scenarios overlap.
Adding their percentages would double count some work. Changes in model
behavior, latency, actual bills and issue resolution are outside this
replay.

## Reproduce

The standard-library commands check the renderer and the internal
consistency of the bundled JSON. Run from this directory with assertions
enabled. For the full reconstruction, use Python 3.12 or later, `uv`,
internet access and about 5 GB of free disk. Inline dependency pins
select DuckDB, NumPy, tokenizers and tiktoken. The first tokenizer run
may retrieve the o200k_base vocabulary. The public data stay under
`DATA`. Use a working copy of the scripts since they regenerate the
adjacent result JSON files.

```sh
export PYTHONDONTWRITEBYTECODE=1
python3 -B test_lineview.py
python3 -B audit.py
uv run --no-project test_replay.py
python3 -B release.py

DATA="$(mktemp -d)"
uv run --no-project inputs.py "$DATA"
uv run --no-project snapshots.py "$DATA"
uv run --no-project replay.py "$DATA"
uv run --no-project coordinates.py "$DATA" "$DATA/matches-all.jsonl"
uv run --no-project wire.py "$DATA"
uv run --no-project sensitivity.py "$DATA"
uv run --no-project gutters.py "$DATA"
uv run --no-project replicate.py "$DATA"
python3 -B audit.py
```

To reconstruct only the ledger for the SDK and model studies, run
`inputs.py "$DATA" --parts main files` followed by `snapshots.py` and
`coordinates.py` with the arguments above. For only the historical cost
study, use `inputs.py "$DATA" --parts main`, `replay.py` and `gutters.py`.
[inputs.py](inputs.py) specifies source URLs and SHA-256 digests for the
archives, tokenizer, tools and SDK constants. [snapshots.json](snapshots.json)
fixes the URL and raw-byte digests and nine original missing-file results.
A previously available file disappearing or changing will stop reconstruction.
No downloaded program, archived command, patch or template is executed.

The optional output `matches-all.jsonl` has 1,865 JSON records sorted by
`issue`, one per matched issue. It is UTF-8 with LF after every record.
Its SHA-256 is
`4be93e28dcc2fdd9b7d0b898700e0818b1d7170628e7ffa22b00b7e9cab6fff4`.
[wire.py](wire.py) requires this exact digest. Fields `split`, `issue`,
`repo` and `base` identify the issue and Git commit. The path `requested`
appeared in the transcript. `path` is relative to the repository root.
`index` locates the zero-based tool message. `size` counts normalized
characters and `n` counts source lines. `key` is the SHA-256 of the ASCII
raw GitHub URL constructed in [snapshots.py](snapshots.py), with the path
URL-quoted. The bytes in `$DATA/source/$key` must hash to the manifest
value at `key`. The original data and file contents remain with their
respective publishers.

## Sample and design

Trofimova et al.'s [OpenHands trajectories on SWE-rebench](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories/tree/35455389ab51bf5e2306bfd436ef72d0f98bf882)
contain 67,074 Qwen3-Coder-480B-A35B-Instruct runs on 6,306 issues in
1,823 repositories. For each repository and issue ID, keep the run with the
smallest SHA-256 of its trajectory ID, without filtering on outcome or length.
Repositories whose lowercase UTF-8 names hash to a first hexadecimal digit
of 0, 1 or 2 form the development set. Its 1,605 issues span 350 repositories.
The test set has 4,701 issues, 1,473 repositories, 299,479 assistant turns
and 294,762 tool messages.

The [local plan](protocol.md) preceded test scoring. Development included
the first 40 snapshot attempts, 38 of which matched. The EOF retry test
was primary. The plan also specified the clipped-view checks against source
rows, budget constraints and later ranged reads. Simulated insertions,
accepted string edits, duplicate checks, tokenizer variants, all-view
padding removal and recent-harness checks are secondary or exploratory.
The plan had no independent registration. Reported 95% intervals are
percentiles of 10,000 paired repository resamples with replacement, seed
251226. Ratios pool the counts within each draw. These intervals describe
variation among the sampled repositories.

## How the labels change

The archived agent ran OpenHands 0.54.0. This version [pins the older
editor](https://github.com/OpenHands/OpenHands/blob/4aae68ae53477d05010a509f1f1e3f02e61b1831/pyproject.toml)
whose [0.3.1 wheel](https://pypi.org/project/openhands-aci/0.3.1/) keeps
a prefix when clipping. Our replay asks what the newer two-sided renderer
would show for the same requested files. [release.py](release.py) checks
that four relevant files in the [tools](https://pypi.org/project/openhands-tools/1.73.1/)
and [SDK](https://pypi.org/project/openhands-sdk/1.73.1/) wheels at 1.73.1
match the pinned Git sources. [Better FS Tools](https://betterfs.dev/comparisons/openhands)
already documented the numbering defect for SDK 1.44.1.

[OpenHands truncation](https://github.com/OpenHands/software-agent-sdk/blob/72acd635ccd02dbec55b1f03aedc106754f13646/openhands-sdk/openhands/sdk/utils/truncate.py#L57-L118)
and [the formatter](https://github.com/OpenHands/software-agent-sdk/blob/72acd635ccd02dbec55b1f03aedc106754f13646/openhands-tools/openhands/tools/file_editor/editor.py#L838-L879)
keep the first and last 7,875 characters of text longer than 16,000
characters and place a 250-character notice without a newline between
them. The formatter numbers the resulting rows consecutively. Let `s` be
the first requested line plus the number of LF characters in the retained
head, and `m` the number of LF characters in the omitted interval. The
row at `s` can join two unrelated fragments. Every row after it has `m` more
preceding line breaks in the original. [lineview.py](lineview.py) prints
`...` on the joined row and adds `m` to each later label. It handles
universal-newline text, splits only on LF and ignores the empty field
after a terminal LF. It needs one scan of the omitted text and no
additional file read.

The [editor API](https://github.com/OpenHands/software-agent-sdk/blob/72acd635ccd02dbec55b1f03aedc106754f13646/openhands-tools/openhands/tools/file_editor/definition.py#L53-L65)
uses one-based inclusive view ranges. An [insertion](https://github.com/OpenHands/software-agent-sdk/blob/72acd635ccd02dbec55b1f03aedc106754f13646/openhands-tools/openhands/tools/file_editor/editor.py#L580-L630)
goes after the given line, with zero selecting the start. A shifted tail
label can be in range and point to the wrong place. The SDK notice itself
recommends searching again. The measurements test whether a number is
usable directly.

### Match the requested files

Choose the first clipped whole-file view per issue. Require a single
preceding `str_replace_editor` view call, paired tool ID, expected path
and editor response header. Join the issue to its base commit in
[Nebius SWE-rebench](https://huggingface.co/datasets/nebius/SWE-rebench/tree/89cdfbab4ab1bd8f5a658bb212d1b63624f4f881).
Fetch at most 10 MiB from the pinned public repository path. Decode
UTF-8 and normalize CRLF and CR to LF. Recreate the historical display
of the first 16,000 characters plus its warning, including the path
header, numbers, tabs and newlines. Require exact equality to the archived
tool response. The unseen suffix may have changed during the historical
run. The replay always uses the base file.

| Split | Issues with a clipped whole-file view | HTTP 404 | Prefix mismatch | Matched issue views | Matched repositories |
|---|---:|---:|---:|---:|---:|
| Development | 518 | 0 | 4 | 514 | 160 |
| Test | 1,373 | 9 | 13 | 1,351 | 632 |

[coordinates.json](coordinates.json) counts each issue once even if its
source file recurs. Of the 1,351 test views, 1,347 have a complete tail
row. All 1,347 displace at least one such row. The median number of omitted
line breaks across all matched views is 196. The 95th percentile is 1,247.5
and the maximum is 60,500.

Of 583,449 complete visible rows, the SDK correctly labels the 295,963
head rows. All 287,486 tail addresses are wrong, or 49.27% of complete
rows (95% interval 48.83–49.78%). Following those addresses would return
different text in 277,274 cases. The other 10,212 hit an identical line
at a different position. The fix retains and correctly labels all
583,449 rows. For each view with a displaced nonempty tail row, inserting
a marker after the label of the last such row in a list of lines lands
at the target 0 of 1,347 times before correction and 1,347 times after.
These are simulated positions. There were zero archived insert operations
in the selected runs.

### Coverage of later requests

Of 4,737 later same-file ranged requests, 3,323 have a response identical
to the numbered source interval at the base commit. Count a request as
covered only if every line has its correct label in the earlier display.
The prefix control uses complete rows from the first 15,750 source
characters, compact numbers and the same final character and Qwen token
caps as the SDK render. The caps shorten 17 prefixes. The compact
two-sided correction preserves every complete row within both caps,
without invoking its fallback that reduces the source limit.

| Verified targets | Count | SDK | Prefix | Corrected |
|---|---:|---:|---:|---:|
| All later ranges | 3,323 | 807 | 1,588 | 1,927 |
| Unique ranges per issue | 3,214 | 770 | 1,518 | 1,855 |
| First range, if verified | 910 | 208 | 421 | 528 |
| First verified range | 979 | 209 | 422 | 595 |
| Accepted edits with a unique base match | 1,541 | 516 | 1,009 | 957 |

The correction gains 1,120 ranges over the SDK and loses zero, a change
of 33.70 percentage points (30.94–36.50). Against the prefix it gains
937 and loses 598, a net 10.20 points (6.55–13.87). It fares worse than
the prefix on edits. Of 2,335 subsequent same-file string replacements,
2,207 returned an edit-success header and 1,541 had a nonempty old string
appearing exactly once in the base file. Exact string replacement can use
visible text without any line label. The original SDK and correction
show the same source text. Historical requests followed a prefix-only
display, so coverage cannot be read as a count of avoidable interactions.

[sensitivity.py](sensitivity.py) independently locates the suffix from
its character offset. The 1,351 views represent 1,343 distinct revision
URLs and 1,300 distinct raw file digests. Counting each digest once gives
277,887 wrong addresses among 564,263 complete rows (49.25%). Of 987
issues with a later range, 910 have a verified first range. Across all
later verified ranges, 47,603 tail rows agree with the base position,
counting each row once per issue. These cover some complete tail rows in
602 views and all complete tail rows in 47. Agreement at a later time
cannot establish the state of the entire file at the original request.

### Separate the label fix from formatting changes

[wire.json](wire.json) isolates each change on the 1,351 matched displays,
including the request path and message wrappers in both token counts.
The SDK and padded patch each emit 25,709,613 body characters or
25,722,276 UTF-8 bytes. The patched response is longer in Qwen tokens in
271 views, by at most 489. Removing left padding makes every corrected
display shorter in both tokenizers. The column at right prices replacement
of just these responses over all 4,701 frozen histories relative to
rendering the SDK baseline for the same 1,351 requests.

| Renderer | Qwen | o200k_base | Whole warm cost change |
|---|---:|---:|---:|
| SDK | 8,162,593 | 7,073,972 | baseline |
| Correct labels, same padding and notice | 8,205,406 | 7,118,594 | +0.0187% |
| Original labels, no padding | 6,992,993 | 5,904,372 | −0.4956% |
| Correct labels, no padding | 7,037,499 | 5,950,687 | −0.4762% |
| Correct labels, no padding, shorter notice | 6,982,407 | 5,893,155 | −0.4997% |

`show(text, wire_notice=marker)` in [lineview.py](lineview.py) matches
the padded correction. Omitting `wire_notice` changes the warning to a
short description of the fragments and omitted newline count. The
`padded` and `bounded` fields in `coordinates.json` both use this shorter
warning. Use `wire.json` for costs of the original notice.

## Removing padding from historical editor views

This post-hoc analysis isolates one formatting decision on the same test
split. Compact line numbers have precedent in [Claude Code's 2.1.86
changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md#2186)
and [discussion of line-number overhead](https://github.com/anthropics/claude-code/issues/20223).
Here every historical response is retained, including repeat reads.

[gutters.py](gutters.py) finds 62,640 tool messages starting with the
editor's `cat -n` header. Four lack an immediate assistant consumer and
four fail the row format check. For each of the other 62,632, require
a single preceding editor view, matching tool ID and path header,
a trailing LF and consecutive positive decimal labels right-aligned
to at least six columns, followed by a tab. Remove only the spaces
before the digits. Keep tabs, indentation, labels, warnings, headers
and all other content. Restoring the padding must reproduce the exact
original response. This verifies reversibility of the representation.
It cannot guarantee identical decisions by a model.

The 62,632 views include 1,536 with a clipping marker. Removing 14,068,086
spaces from 4,058,122 rows saves **8,115,492 wrapped response tokens** on
each tokenizer. Every view but one becomes shorter, and one ties.
For a label with `d` decimal digits, the empirical saving
`min(2, max(6 - d, 0))` predicts each response total exactly. There are
4,057,394 rows with one to four digits, 704 with five and 24 with six.
This is an observation for these formats and encoders.

| Quantity | Historical | Unpadded |
|---|---:|---:|
| Qwen wrapped view tokens | 56,687,652 | 48,572,160 |
| o200k_base wrapped view tokens | 51,002,396 | 42,886,904 |
| Qwen fresh prompt tokens | 251,093,995 | 242,978,503 |
| Qwen cached prompt tokens | 9,700,618,562 | 9,312,379,513 |
| Qwen output tokens | 64,442,459 | 64,442,459 |
| Assistant turns | 299,479 | 299,479 |

Across all histories this reduces modeled warm cost by 3.174%
(3.076–3.262%) and cold cost by 3.882%. About 2.02 extra turns per
issue at the historical mean warm cost per turn would consume this
difference. A new representation starts with the first delivery of each
response. Rewriting an already cached prefix could introduce other costs.

For each of 4,701 histories compare the largest input prompt to a fixed
token limit, with no reserve for a completion. At 32,768 tokens, 72 of
4,413 over-limit histories now fit. At 65,536, 129 of 949 now fit.
At 8,192 or 16,384 all histories remain over the limit, and at 131,072
all already fit. No history moves in the other direction. These counts
in [gutters.json](gutters.json) refer to reconstructed, uncompressed
histories, independent of any actual context-management policy.

## An adjacent retry after reading past EOF

The [pinned OpenHands editor](https://github.com/OpenHands/software-agent-sdk/blob/72acd635ccd02dbec55b1f03aedc106754f13646/openhands-tools/openhands/tools/file_editor/editor.py#L389-L450)
already clamps an oversized end. The [SWE-agent editor](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/tools/edit_anthropic/bin/str_replace_editor#L438-L487)
rejects it. [replay.py](replay.py) studies a bounded response for
harnesses that reject. On an already authorized stable text snapshot
with `N` lines and a typed range `1 ≤ a ≤ N < b`, return lines `a` through
`N` with the exact EOF disclosed. If the wrapped reply exceeds the cap,
keep the validation error. The handler neither changes the start nor
performs any write. In the negative control, 42 of 95 invalid starts
led to another same-path request, with no uniquely implied start.

Of 77,329 paired editor views including 46,704 ranged reads, 2,138 match
the oversized-end validation result and echoed request. The next
interaction is another same-path view in 2,124 cases. Of those, 1,976
ask for exactly the same start and EOF, using an explicit last line,
`-1`, or a whole-file request from line 1. No such retry carries assistant
prose. Two answers fail the complete numbered-payload check.

| Cap in wrapped Qwen tokens | Eligible retries contracted in replay | Issues affected |
|---:|---:|---:|
| 128 | 123 | 118 |
| 256 | 659 | 590 |
| 512 | 1,363 | 1,115 |
| 1,024 | 1,849 | 1,425 |
| 2,048 | 1,965 | 1,495 |
| 4,096 | 1,973 | 1,500 |

At 1,024 tokens the credit covers 86.48% of eligible errors (84.78–88.10%)
and 30.31% of issues (28.22–32.37%). Of the 1,849 bodies, 1,482 agree
literally before the added note and 367 require dropping a phantom final
empty row from a historical whole-file response. Retain the 125 known
over-budget errors. Charge each of the other 164 cases the larger of
the original error and the entire cap and allow no call reduction.
The replay removes 118,937 generated tokens, leaves 297,630 turns and
models 0.427% lower warm cost (0.391–0.465%) or 0.573% lower cold cost.
The conservative charge makes 124 histories costlier. See the [test
ledger](replay-test.json) and [development ledger](replay-dev.json).
The change in calls is conditional on all subsequent recorded actions
remaining fixed.

[replicate.py](replicate.py) checks adjacency in other archives. For
[SWE-smith](https://huggingface.co/datasets/SWE-bench/SWE-smith-trajectories/tree/08e109b4a59eaeebf80e4675cd125d42e7ac99a4),
exclude instance IDs from development shard 0 and select one run per
remaining ID from shards 1–7 by minimum SHA-256 of trajectory ID, breaking
ties by shard and row. Of 10,356 runs, 1,188 errors qualify and 1,086
retries ask for the same interval. Of these retries, 385 include prose.
Strict numbered results verify in 173 cases, rising to 1,084 when
allowing a final bare number in the XML archive.

As an exploratory check, use shard 0 for each of OpenHands and SWE-agent
in [P0u4a's Open-SWE-Traces](https://huggingface.co/datasets/P0u4a/Open-SWE-Traces/tree/b2a38bbb486d2b42d0867bca0b217ae00e058799),
Qwen3.8-Flash-Next, medium thinking, SWE-rebench-v2, 2,500 runs each.
The intervals match on 258 of 348 and 286 of 354 eligible errors,
respectively. All such matches carry recorded reasoning. We assign no
savings to either external archive. See [replication.json](replication.json).

## Accounting assumptions and provenance

[qwen.py](qwen.py) reconstructs the archived system and user text, tool
definitions, typed arguments, assistant messages, tool observations,
assistant headers and stop tokens using the [pinned Qwen tokenizer
and chat format](https://huggingface.co/Qwen/Qwen3-Coder-480B-A35B-Instruct/tree/9d90cf8fca1bf7b7acca42d3fc9ae694a2194069).
It counts each original prompt prefix again after the intervention.
The o200k_base check encodes the same wrapped strings as ordinary text.
Only Qwen is used for the full histories.

For growing input prompts `P_i` and total completion tokens `O`, perfect
reuse of the previous input gives `F = P_last` fresh input tokens and
`C = sum(P_i) - F` cached input tokens per history. Prior outputs enter
the next prompt as fresh input. Illustrative warm cost is
`F + 0.1 C + 4 O`, cold cost is `F + C + 4 O`. Fields ending in `10`
store tenths of a cost unit. There is no eviction, cache-block rounding,
context elision or cross-history reuse. Actual serving templates, cache
hits, model adaptation, I/O, local rendering and tokenization time,
tool fees and wall-clock costs are unmeasured.

The linked Nebius and P0u4a datasets are credited under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The SWE-smith dataset lists the MIT license. This supplement selects
runs, checks archived responses, reconstructs hypothetical displays
and reports summaries. The source files at their public Git revisions
remain subject to the licenses of their respective repositories.
