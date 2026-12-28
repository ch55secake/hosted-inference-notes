# Large input warnings for OpenCode

The observer is a passive example for an intermediary with permission to inspect one current session. It issues a numeric signal when an upcoming primary request could report at least 8,192 fresh input units. It never alters the prompt, model, tools, title, permissions or history. It has no automatic installation or registration. Nothing in these measurements establishes a reduction in provider usage or cost.

## Try the local replay

From the directory containing this guide, use Node.js 24. The example contains five fictional assistant decisions. No client, model, service or network is required.

```sh
node report.mjs < preview-example.json
node report.mjs --approximate < preview-example.json
node test_boundary.mjs
node test_light.mjs
```

The example catches all three large decisions with no false alarms under `strict`. Allowing intervening system records in `with_system` adds one false alarm. The other rows isolate tool continuations, completed compactions, returns after eight hours and the extra returns enabled by the system option. The input includes invented usage values to exercise boundaries.

To use a trusted local OpenCode v2 export in the supported shape, replace `preview-example.json` with its local filename. Do not upload it. The reader accepts one UTF-8 JSON object, up to 128 MiB, with `info.id` and chronological `messages`. It requires distinct message identifiers, a consistent session and an agent, model and provider identifier on every assistant decision. Treat a submitted assistant event as a primary request on its observed route. The reader assumes each route would have been approved separately. A real client supplies an explicit route. The reader counts missing fresh input as zero when scoring. Summaries can still reveal sensitive information about a small session.

- `tp` counts true warnings, `fp` false warnings, `fn` missed large inputs and `tn` correctly unflagged inputs.
- `captured / volume` weights large requests by their entire reported fresh input. It gives a measure of coverage. None of those units has been avoided.
- Every warning is advisory. Silence includes unknown or unsupported input. A false alarm is possible even when the local tokenizer is exact. A reuse change, hidden prompt insertion or missing counter can invalidate the forecast.

## Choose a counting rule

The default split rule uses the ordinary tokenizer's initial pattern without a vocabulary. Every nonempty piece costs at least one ordinary token. For the studied rank table no token exceeds 128 bytes. Small byte counts can rule out a large local estimate before splitting. Ambiguous cases stay silent. At the studied threshold, 375 of 420 large eligible tool continuations were flagged with four false alarms.

`--approximate` adds an empirical allowance of 211/9,862 of the difference between UTF-8 bytes and the piece lower bound, rounded down. This single coefficient was fitted on 2,377 earlier supported pairs. It caught 409 of 420 with seven false alarms. It is specific to this measurement setting. The optional path does not remove a warning already supported by the bound.

For full local counting, supply a previously obtained ordinary `o200k_base` ranks file. The open-source implementation checks its expected digest and never downloads a replacement. The dictionary is excluded from this distribution. The fixture commands below use the shell variable `RANKS` for a local path.

```sh
node report.mjs "$RANKS" < preview-example.json
node test_light.mjs "$RANKS"
node time_warnings.mjs "$RANKS"
```

The last command times constructed messages in memory. Its comparison includes full counting, byte and split bounds with full fallback, and the two smaller modes. Full counting caught 418 of 420 with six false alarms on the eligible field pairs. Formula agreement and actual request size are different tests.

## Connect a reporting callback

[warn.ts](warn.ts) adapts the [pure rule](boundary.mjs) to the OpenCode 2.6.7 effect interface used in the isolated tests. Call `attachWarning` inside a compatible plugin effect with the existing plugin context, an approved route, an optional counter getter, and a bounded synchronous reporting function. The example assumes the surrounding integration already has `ctx`, `route` and `display`. No service identifier or credential is embedded.

```ts
import { attachWarning } from "./warn.ts"

yield* attachWarning(ctx, route, undefined, display)
```

The route has `providerID`, `id` and an optional `variant` that must match exactly, including presence or absence. A getter returning a preloaded ordinary counter enables full counting. For explicit calibration without a vocabulary, pass `undefined` for the getter and `{ approximate: true }` as the fifth argument. With `{ allowSystem: true }` a return can cross a system record. The default stops there. Both settings stop on intervening model, agent or location switches. The return rule examines at most 64 preceding records before the latest user or synthetic trigger. The clock must be strictly more than eight hours past the preceding stream with a prior prompt of at least 8,192. No inference about an actual cache expiry follows.

The callback receives a frozen object with only `reason` and `threshold`. Use it for a local, nonblocking indicator. Do not pass the context or event into the reporting sink. A synchronous throw in the callback is contained. A callback that stalls the event loop would still delay dispatch. The example has no persistent state and does not deduplicate repeated callbacks. The caller owns retries and session lifecycle. Withhold observations when session or route compatibility is uncertain.

| Reason | Meaning |
| ---: | --- |
| 1 | An adjacent supported tool result crossed the local threshold by a bound or a full count. |
| 2 | The latest event is a completed compaction. No size estimate for the summary is assumed. |
| 3 | A large prior prompt and a long return met the time rule. |
| 5 | An opt-in approximation added a warning beyond the bound. |

The double-checks used 12 paired, disposable client configurations with an inert receiver, invented counters and generated files. All 84 paired request bodies matched. The estimates did not trigger a denial, retry or truncation. On 11,077 earlier decisions the conservative guards plus full counting caught 528 of 734 large inputs with 12 false alarms. Most of the gap from the eligible tool result comes from decisions without an immediately preceding supported tool result.

The split expression and attribution are in [o200k.mjs](o200k.mjs) and [LICENSE-tiktoken.txt](LICENSE-tiktoken.txt). The experiments used Node.js 24.22.2 and OpenCode 2.6.7 on macOS. The historical field source was OpenCode 2.5.1 on one workstation.
