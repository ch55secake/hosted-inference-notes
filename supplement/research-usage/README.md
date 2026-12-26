# Recovering Claude Code estimates from cache writes

Working paper 36. [The frozen plan](protocol.md) covers a reconstruction after hiding prices, a fallback when session counters are also missing, and controlled event loss. Revision `1480533` predates the held-out run-level checks. [summary.json](summary.json) contains aggregates only.

## Use the offline meter

Copy `meter.py` alone. Use Python 3.11 or newer. Feed it **existing Claude Code JSONL events** from a complete, ordered capture. Do not start a new run to measure an old one. The CLI reads one JSON object per line on stdin. It writes one JSON object to stdout and never prints prompts, message contents or identifiers.

```sh
python3 -B meter.py < existing-events.jsonl
python3 -B meter.py --mode requests < existing-events.jsonl
python3 -B meter.py --mode fallback < existing-events.jsonl
```

* The default `parity` checks agreement between one-hour cache writes summed once per distinct request and once per distinct local result. An unsupported input or disagreement returns an `abstain` reason with exit status 2. On the 108 primary records, the default accepts 106, all exact, and refuses both intact disagreements. Deleting one positive long-write request made the check refuse every damaged stream.
* `requests` only needs the four session counters and incremental request usage plus tariff metadata. It matches the whole primary panel. It returns an incorrect price on all 108 targeted omissions. Use it only when the complete stream is independently available.
* `fallback` skips the session counters entirely. It requires a single local result per session, no evidence of children and exact agreement between local and deduplicated incremental inputs and cache writes. It accepts 85 primary logs and is wrong once. It recovers no exact prices in the costliest eleven. Treat this as an unverified diagnostic.

A caller embedding the meter can instantiate `meter.Meter()`, call `.add(event)` on each parsed event, then call `.finish()` once after the final event. Discard a meter after any exception. The result includes a nine-place decimal string `estimate_usd`, integer `nanodollars`, `usage` and `requests`. Usage fields are fresh input, all writes, cache reads, output and long writes. Long writes are a subset of all writes. Memory grows with distinct request and result identifiers. There is no network client, external package, credential lookup or event execution in the meter.

The meter targets the observed Claude Code 2.1.280 stream format for standard global first-party `claude-opus-5-5`. Require both request and message IDs on assistant events, a session ID, and a UUID for each result. Numeric output from another schema, model, geography, tariff or client version is unvalidated. A resumed session may include unobserved history. Identifiers cannot recover absent events. Both sources may be wrong together.

## Accounting

Use [the standard schedule](https://platform.claude.com/docs/en/about-claude/pricing) as checked on 26 December 2026. Each fresh input token contributes 4,000 nanodollars, each read 200, each cache write 5,000, and each output 20,000. A write with a one-hour lifetime adds 3,000 more. [Claude's usage documentation](https://code.claude.com/docs/en/agent-sdk/cost-tracking) describes repeated assistant deliveries and differences in scope between `usage` and `modelUsage`. [Issue 899](https://github.com/ccusage/ccusage/issues/899) discusses the omitted premium. The reference is the CLI's estimated cost. Billing, custom pricing and actual inference routing are unknown.

In the primary 108 high-effort coding records, pricing every write as short understates the reference by USD 91.85052 out of USD 1,810.6224428. The much stronger distinct-local-result lifetime baseline misses by just USD 0.021291 summed over two runs. All 216 medium-effort eligible records explicitly say `not_available` for inference geography and receive no estimate. Under an exploratory global schedule their CLI estimates all match. That diagnostic leaves the planned abstentions in place.

## Verify and reproduce

Run these commands here. The offline tests use synthetic streams. The verifier checks file integrity, inventory, coverage and stress-test arithmetic.

```sh
python3 -B -m unittest -q test_meter
python3 -B verify.py
```

For raw replay retain the sibling [paper 32 source directory](../research-claude-sources/) and its [three public Opus dataset pins](../research-claude-sources/opus-pins.json). The loader uses the pinned project hash split and the existing per-record provenance function. It never invokes the grade reader or acquires a different model family. The source release has no explicit redistribution license for these logs known to us. Keep any permitted local replica private and outside version control. The following commands use a previously populated cache containing `low/`, `medium/` and `high/`.

```sh
python3 -B report.py "$CACHE"
python3 -B verify.py --raw "$CACHE"
```

To obtain the required public records where permitted, set `CACHE` to a private directory outside the checkout and add `--fetch` to the report command. This optional flag uses HTTPS and verifies the pinned dataset trees and individual content digests. It retrieves the selected owner split for all six effort/task panels plus the high-effort development panel. Only numeric usage, structural metadata, and provenance matches enter the analysis. No task text, user content or project-level result is released.

`report.py` regenerates all summaries in memory and compares them byte-for-byte. To keep a copy, add `--output` followed by a new filename. `verify.py --raw` independently inverts the primary price relation, deduplicates by assistant message ID, checks the request mapping, and reproduces the high-cost tail, main controls and selected owner bootstrap intervals with rational arithmetic.

The summary's `nusd` amounts are integer nanodollars except the numerical median, which can be a half unit. Absolute errors are sums over reported records, with reference spending on the same records as denominator. Undefined errors remain null. Each panel includes all records, its costliest tenth and child-presence strata. Stress treatments duplicate the stream, duplicate assistant deliveries, insert a conflicting request and withhold all deliveries of the first request with a positive one-hour write. The `post_hoc` block records the pricing-schedule sensitivity and the local-counter mismatch after removing aggregate telemetry.
