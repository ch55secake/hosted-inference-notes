# Recognising an answer among progress updates

**ch55secake** · Study 88 · 28 December 2026

[Paper](../../../pdf/88-answer-phase.pdf) · [Try the cases](../explore.html#phase) · [Tables](../RESULTS.md) · [Evidence and limits](../EVIDENCE.md)

In 8,972 additional GPT-6.3 Astra decisions, text alone marked all 330 normal reports and 540 other decisions. Scanning the recorded text phases up to the first tool found the same 330 reports with one extra signal. The extra decision ended in error. The stored phase does not establish when a provider sent it.

## Try the observer

Run these examples from this directory with Python 3.11 or newer. No third-party package, account, database or client is needed.

```sh
python3 -ISB demo.py
python3 -ISB results.py
python3 -ISB test_phase.py
```

[The demonstration](demo.py) shows a provisional signal, an intervening tool, a reclassified message and a host error. [The observer](observer.py) is a standalone Python module for already decoded Responses events. It retains a small amount of ordering and phase state. It neither stores text nor forwards requests. There is no automatic installation.

Create a separate `Hint` for each response. Call `feed(event)` in order, then call `close(clean_stop)` even on failure or cancellation. Use the actual normal host result for `clean_stop`. Pass `False` on failures and incomplete streams. A transport completion alone cannot prove the host has stopped. Applications must still handle normal completion even when the observer returns no signal.

| Return | Suggested use |
| --- | --- |
| `preview` | Prepare a reversible view. Keep the agent running. |
| `withdraw` | Discard the preview, including unfinished work tied to it. |
| `confirmed` | A preview survived through a clean host stop. Use the ordinary final answer. |
| `None` | No change. An unsupported stream can produce no hint at all. |

Bind a review to its actual revision. Invalidate the preview on changes or session switches and close the old observer. The module assumes events for one response in sequence, with item identities and nonoverlapping supported item lifetimes. It deliberately declines other forms. It is a display aid. Do not use its cues to authorise actions, suppress tool calls, announce success or decide that the task has ended.

See the [OpenAI guidance on assistant phase](https://developers.openai.com/api/docs/guides/reasoning) and [Responses event definitions](https://developers.openai.com/api/reference/resources/responses/streaming-events). Preserve the original phase if replaying history. The exercise includes inconsistent labels to test withdrawal. Their presence in the fixture says nothing about the frequency of those events in production.

## Replay a phase-only projection

[The reduced reader](transfer.py) needs one JSON object per decision in a local JSONL file. The following invented example uses three decisions from one session. A decision is a report when it has nonblank text, no tool, a normal stop, no error and no retry.

```json
{"stop":false,"clean":true,"parts":["commentary","tool"]}
{"stop":true,"clean":true,"parts":["commentary","final_answer"]}
{"stop":false,"clean":false,"parts":["final_answer"]}
```

Keep the order. For every tool use `tool`. For each nonblank text part use its `native.phase` value if it is `commentary` or `final_answer`, otherwise `unknown`. Omit blank and non-text, non-tool parts. The boolean `stop` tests for the recorded `finish` value `stop`. Set `clean` only when there is no error or retry. Project labels may be arbitrary provided they identify the same grouping across sessions.

```sh
python3 -ISB transfer.py A=/path/to/first.jsonl B=/path/to/second.jsonl
```

[Additional aggregate results](extra.json) include all five populations. The `text` rule fires at any first nonblank text before a tool. `phase` requires the final label there. `scan` waits for any final label before the first tool. `any` ignores the tool boundary. `all` gives the full decision count. A report can describe an unsuccessful task.

[The linked analysis](decisions.py) uses the [version replay format](../preview/README.md#local-revision-replay) and each text part's `native.phase`. Run it the same way as `transfer.py` with the full local format. [Counts and envelopes](decisions.json) distinguish first-token to stream end from first-token to completion. Neither interval gives the first arrival of the phase. The `patch_` rules allow a single offer after a valid patch and an unbroken pending revision. They check snapshot equality through the report, including the decision containing the text.

## Reproduce the client comparison

[The optional client driver](client.py) needs the pinned OpenCode 2.6.7 executable, macOS sandbox support, the adjacent [client controls](../client/) and the three files from the [host fixture](../../agent-actions/host/). The volume archive includes these dependencies. The receiver runs on loopback with an inert key and a disposable profile and uses no hosted model. The temporary server-side observer decodes only the generated stream. The study uses the native Responses provider. Separate from this exercise, a production integration would need authorised access to actual stream events.

```sh
python3 -ISB client.py smoke
python3 -ISB client.py > /path/outside/study/trials.jsonl
python3 -ISB results.py /path/outside/study/trials.jsonl
python3 -ISB unfinished.py
```

Keep new files outside the checked inventory. [The 66 paired-arm client runs](calls.jsonl) form 33 matched pairs. There are 72 request pairs. Request bytes are compared after masking the generated fixture directory and session prompt-cache key. Both clients apply the same patch and retain all answer parts, including a following read in two cases. Timing differences will vary.

* [Five event groups](frames.py) use stages 0 through 4. The last events are item addition, first text, content completion, item completion and response completion. Paced cases wait 50 ms, 150 ms, 150 ms and 150 ms after stages 0 through 3 and sample the database after each wait. The last three pairs across blocks with `slow=false` have no deliberate waits or intermediate samples.
* [The timing reducer](results.py) regenerates [the measured summary](results.json). Times are microseconds. Each range gives minimum, median and maximum for three observed trials. `output` is time to the CLI text line, `remaining` is time to sending the rest of the text, and `notice` is time to the client's step finish. Negative remaining time means the rest had already been sent.
* In the trial rows, `-1` means the selected row or continuation is unavailable, `0` no phase, `1` final and `2` commentary. [The additional 20 runs](unfinished.jsonl) include the length and phase of every text row, including empty placeholders. [The follow-up driver](unfinished.py) samples them at each event boundary and after process exit.
* [The tests](test_phase.py) exercise 5,460 projections and 397 stream and closure controls, check the stored numbers and independently verify the incomplete-row follow-up.

The records contain generated timings and count tables. No actual engineering messages, provider stream logs or session identifiers are included.

Codex assisted with research, analysis and writing.
