# Public trial metadata for Terminal-Bench 4.1.0

This directory supports the submitted-system ordering study and its model-label audit. It contains identifiers, costs, grade fields, usage, timestamps, provenance and SHA-256 digests. It contains no tasks, prompts, commands, tool responses, transcripts, reasoning text or credentials. All checks use Python 3.11 or newer and its standard library. Run them here, with the three frozen label files in the sibling `research-frontier/` directory.

## Offline verification

```sh
python3 -B -m unittest -q test_loader
python3 -B loader.py --split all
```

The loader checks `SHA256SUMS`, pinned split digests, 765 distinct trial UUIDs, five slots per task and system, model and harness fields, joins, flags, counts and the summary files. The tests include fabricated mismatches and network errors with no network access. To inspect the published metadata in Python, `from loader import trials` exposes `trials("dev")` and `trials("test")`. Each record contains `job`, `detail` and `session` dictionaries. The default split is development.

## Sources and scope

The [official submission directory](https://github.com/harbor-framework/terminal-bench/tree/567c989ec147751f955f5e29f6c2d57a51f636f2/leaderboard/submissions) is pinned at `567c989ec147751f955f5e29f6c2d57a51f636f2`. Exact URLs, checksums, job IDs and UUID-set digests are in [submissions.json](submissions.json). All three submissions specify maximum reasoning effort.

| Submitted model | Harness | Job | Display date | Filename date |
|---|---|---|---|---|
| anthropic/claude-opus-5-6 | Claude Code 2.1.354 | [Harbor](https://hub.harborframework.com/jobs/2415032e-4962-550f-8fb8-3ca5264efa13) | 2026-12-21 | 2026-12-22 |
| anthropic/claude-sonnet-5-6 | Claude Code 2.1.354 | [Harbor](https://hub.harborframework.com/jobs/5559045d-9e34-59e4-b0cf-ef4825aa86b0) | 2026-12-21 | 2026-12-22 |
| openai/gpt-6.3-astra | Codex 0.177.1 | [Harbor](https://hub.harborframework.com/jobs/4b30c4e8-e97e-5c34-9e4f-05dfc27246f6) | 2026-12-11 | 2026-12-12 |

Each job spans midnight UTC. The ledger field `submission_date` uses the filename date. [acquisition.json](acquisition.json) records the UTC windows, job body digests and request history from 26 December 2026. The [GitHub license](https://github.com/harbor-framework/terminal-bench/blob/567c989ec147751f955f5e29f6c2d57a51f636f2/LICENSE) is Apache 2.0. The [Harbor Hub terms](https://hub.harborframework.com/terms) address submitted content and results separately. This release makes no license claim for hosted trajectories. Keep any permitted local downloads outside version control and observe the [acceptable use policy](https://hub.harborframework.com/acceptable-use).

The three GitHub lists exactly match the public Harbor latest-attempt UUID sets, including five slots for every one of 66 tasks. Each submission has zero disqualifications. We excluded 15 uncertain or sensitive task labels before trajectory acquisition. The fixed partition in [the study plan](../research-frontier/protocol.md) has 11 development and 40 evaluation tasks. Every retained slot is present. Within each system and label, `trial_rank` runs from zero to four in increasing SHA-256 order of the lowercase UUID text without a newline. The first development probes used rank zero. This ordering does not encode shared randomness or grade.

[retries.json](retries.json) compares the official selections to all 1,134 public attempt records. Within a public trial name, the selected record always has `attempt=1` and the largest retry index. The 10, 10 and 124 earlier rows across all labels, respectively, remain outside the submissions. Earlier records contribute no additional trajectories or charges here. Reported trial cost and elapsed time may omit earlier execution overhead.

## Files and definitions

* `dev.jsonl` and `test.jsonl` project job rows. `id` is the public trial UUID. `reward` is the published binary outcome. `cost_usd_decimal` preserves the decimal value, with `cost_usd` provided for convenience. Missing means unknown. Astra has 4 missing development and 26 missing evaluation prices.
* `*-details.jsonl` gives `grade` from the public detail verifier rewards, `job_eval_reward` from the job evaluation array, and their separate equality flags against `reward`. All 765 agree. No separate adjudication history is asserted. Phase durations, including `agent_execution_us`, and the full trial duration are signed integer microseconds between recorded UTC endpoints. All 765 agent durations are present. Each label has one task digest across all 15 slots. Public verifier settings give no version. Claude omits no timeout fields but sets both to null. Astra omits both. All have verification enabled.
* `*-sessions.jsonl` pins ATIF-v1.7 by size and SHA-256 and hashes the distinct ATIF session identifier separately. It preserves the header, exact agent-step model names, coverage of each numeric metric, sums of observed values, timing summaries, and ATIF final metrics. Only steps with source `agent` enter `agent` and `by_model`. Their first and last timestamps, range and adjacent interval counts describe recorded events. They cannot identify model latency or billable time. Unreported values contribute no entry to `sum_reported`. Check `reported` for coverage. Compare integer token totals exactly and dollar values within an absolute USD 0.0000001. Missing comparisons are null. ATIF final cost on all Claude trials has `cost_source=claude_code_estimate` and `cost_from_cli_result=true`. Job and final token counts sometimes differ, so keep each source distinct. Submitted charges are estimates and do not establish an invoice.
* `*-summary.json` tabulates the [identity protocol](../research-frontier/identity.md) by submitted system. The first applicable class is 1 missing, 2 incompatible harness, 3 missing usable labels, 4 requested header and named steps, 5 one other consistent model, or 6 remaining discordance. Only an exact documented provider prefix may be removed. Class 4 counts all matching named steps and reports the stricter no-unnamed subset separately. All 50,287 agent steps here are named and timestamped. Labels alone cannot identify routing, fallback, or serving weights. Submitted records remain intact.
* [job-comparison.json](job-comparison.json) checks the full 330 rows per job. GitHub and Harbor agree on success totals. The [official metrics function](https://github.com/harbor-framework/terminal-bench/blob/567c989ec147751f955f5e29f6c2d57a51f636f2/leaderboard/src/leaderboard/core/metrics.py#L145-L171) puts the job input count in `uncached_input_tokens` and adds only input and output for the total. Cached tokens are a separate field. Both Claude price sums agree after rounding to cents. The current available Astra prices sum to USD 1,330.2580684 across the full job with 40 missing, while the pinned submission reports USD 1,653.02. We preserve the difference without imputing individual charges.

## Optional local reacquisition

Only use a private directory outside the checkout. Read the source terms first. Allow about 3 GB for all ATIF objects. The scripts use only published, anonymous read interfaces and never run downloaded material. Change `--split all` to `--split dev` on every relevant command to retrieve only development trajectories. Bulk job metadata covers the complete submissions either way.

```sh
RAW="$(mktemp -d)"
python3 -B acquire.py "$RAW" --split all --workers 3
python3 -B audit.py "$RAW" --split all --workers 2
python3 -B retries.py "$RAW"
python3 -B census.py "$RAW" --split all
python3 -B loader.py --split all --raw "$RAW"
python3 -B snapshot.py "$RAW"
```

For a repeat offline verification of that cache, run only `python3 -B loader.py --split all --raw "$RAW"`. This rechecks pinned submissions, public ledgers, projected detail and task metadata, and every downloaded byte digest before recomputing the session census. `snapshot.py` records a new acquisition history under the cache. Its timestamps, repeated reads and bulk transport hashes can vary. The released session digests and projections stay fixed.

The [Harbor client](https://github.com/harbor-framework/harbor/blob/459ff6ec99417589b7f679d14ddf3b3f0ae4f1dc/src/harbor/hub/client.py) and [benchmark retrieval example](https://github.com/harbor-framework/terminal-bench/blob/567c989ec147751f955f5e29f6c2d57a51f636f2/leaderboard/src/leaderboard/ci/analysis-task-template/environment/fetch_trajectory.py) document the public route. The Hub web UI returned HTTP 403 during discovery. The scripts use the distinct public SDK interfaces. They parse only the published project identifier from a pinned configuration file. They never use login credentials or follow redirects. They call only the read RPCs `get_job_trials` and `get_trial_detail`, confirm public visibility and the UUID-specific path, and read `results/trials/{id}/trajectory.json` from public storage. Raw files stay at `$RAW/atif/{split}/{model_name}/{id}.json`. The local method `trial.trajectory(raw_directory)` is an explicit opt-in to digest-verified, inert JSON. Never execute its contents. The optional `census.py --tool-counts` flag produces a local derivative containing only additional counts.

The acquisition log includes three initial development downloads and repeated public metadata probes. Audit and acquisition overlapped, so some fields came from a cached projection and some were checked on a second read. All 765 distinct trajectory reads succeeded on the first request, with 2,940,923,677 bytes in total. Each object has a distinct session digest and byte digest. Transient transport errors and HTTP 408, 425, 429, 500, 502, 503 or 504 permit five retries after 1, 2, 5, 10 and 20 seconds, respecting longer numeric Retry-After values. Deadlines are 90 seconds per network operation. Errors are logged in the cache. A repeat run reuses cached objects and does not substitute another trial for a mismatch or failure.
