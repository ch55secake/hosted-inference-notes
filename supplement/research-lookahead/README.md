# How much time can perfect tool-result prediction save?

26 December 2026 · [Paper 12](../../pdf/12-lookahead.pdf)

The recorded gaps account for 56.4% of summed serial time across 20,121
coding calls. Even perfect prediction one response ahead could hide only
4.12% of that serial time. Excluding any fraction of each gap as idle
can raise the percentage to at most 8.62%. Unlimited lookahead has a
14.36% ceiling under the same assumptions.

[Replay code](overlap.py) · [Aggregate timings](overlap.json) · [Offline checks](verify.py)

## Try a different trace

Run from this directory with Python 3.11 or later. The calculator takes
a JSON array of independent chains. Each call is a pair
`[model_ms, preceding_wait_ms]` of nonnegative integers. Begin each chain
with zero wait. Omit text, tool arguments and identifiers.

```sh
printf '%s\n' '[[[5000,0],[3000,120000],[7000,0]]]' | python3 -B overlap.py --chains -
python3 -B verify.py
```

The first command also accepts a filename in place of `-`. Here 15 seconds
of model work and a 120-second wait give a 135-second baseline. With
one response ahead, three seconds can overlap the wait. Depth two hides
all ten seconds of generation after the first call. The corresponding
reductions in `savings_pct` are 2.22% and 7.41%. If the unproductive part
of the wait is removed from both schedules, the largest possible reductions
in `bound_excluding_arbitrary_waits_pct` are 16.67% and 40%.

The second command checks the published percentages against the aggregate
durations and verifies Proposition 1 on every chain of one to five calls
with durations in `{0,1,2}`, a zero first gap and positive total model time.
It checks each depth from one to the chain length, including 107,402
combinations of chains and depths and 1,640,186 choices of shortened
integer waits. It requires no database or model access.

## Experiment

Imagine a model asks to run a build. Immediately start the next model request assuming that the build passed. At the end, use the response only if the tool output matches the assumption. Give this strategy every favorable condition: all predictions correct, no extra cost or latency, full overlap of model and real work, no extra queueing, no added effort. Never act on unverified outputs. A response depends on the previous response; the real tool work starts only once its parent response has been confirmed.

Use the same 12–23 December 2026 UTC GPT-6.3 Astra sample as paper 03. A session boundary, compaction, input shrink or model change ends a segment. A user marker starts a new chain. All 309 segments and 20,121 request lengths and durations match the earlier extraction. This replay uses millisecond timestamps, 1,318 chains, and 18,803 gaps. Negative gaps (15) count as zero. No text, arguments or tool results enter the analysis. Counts identify recorded assistant messages with usage rather than individual provider attempts.

Measure generation `m_i` from the assistant record's creation to its streamed timestamp. This includes any service work inside those timestamps. `g_i` is the subsequent request's start minus the preceding record's streamed time, floored at zero; take `g_1=0`. In other words, `g_i` precedes response `i`. A gap might include scheduling, coordination, other agents or idle time. We do not assume that every gap is an actual tool. Summing serial stretches avoids mistaking concurrent session timestamps for a single wall clock.

| Included gaps | Calls | Model s | Wait s | One ahead | Two ahead | Four ahead | Unlimited |
|---|---:|---:|---:|---:|---:|---:|---:|
| All within a chain | 20,121 | 243,362 | 314,487 | 4.12% | 5.37% | 6.46% | 7.32% |
| Break again at ≥60 s | 20,121 | 243,362 | 28,807 | 6.57% | 7.72% | 8.46% | 8.65% |
| Last four days, all | 5,668 | 65,556 | 74,235 | 5.15% | 6.86% | 8.35% | 9.38% |
| Last four days, break at ≥60 s | 5,668 | 65,556 | 9,159 | 6.82% | 8.23% | 9.18% | 9.43% |

Percentages are reductions in summed serial seconds, not multiplicative speedups. Last four days refers to the start date of a segment, not an independent replication. Long idle intervals can inflate the denominator. The next bound avoids choosing which gaps to count.

## The upper bound with arbitrary idle time removed

For one response ahead, the best overlap is `S = sum_i min(g_i, m_i)`. A two-minute wait followed by three seconds of model execution saves at most three seconds. Here `S` is 22,969 s (6.38 h). Let `M` be all model time. Remove arbitrary fractions of any gaps while keeping the same model workload. The remaining useful overlap `S'` cannot exceed `S` or remaining wait `G'`. Therefore

```
S' / (M + G') ≤ S' / (M + S') ≤ S / (M + S).
```

The right side is **8.62%** overall and **9.89%** on the last four days. In particular, even a perfect runtime cannot reach a 20% workload-level time reduction from one-step overlap alone in this accounting.

For a depth `d ≥ 1`, let `F_i` denote the finish of generation `i` and `C_i` its commit. With initial times zero, the earliest schedule obeys

```
F_i = max(F_(i−1), C_max(0,i−d)) + m_i
C_i = max(F_i, C_(i−1) + g_i).
```

Unlimited depth gives `C_n = max_i (sum_{j≤i} m_j + sum_{j>i} g_j)` per
chain. The script checks this identity separately.

For **any fixed depth**, the recurrence describes the longest path in
a graph of dependencies. A path visits each wait at most once. Removing
one second of wait therefore cuts the completion time by at most one
second, and the serial baseline falls by exactly one second. The time
saved, `S`, cannot increase.

To attain the bound, take the earliest schedule for that depth and
remove every interval when the model is idle. Keep each wait only where
it overlaps generation. This preserves event order, the limit on pending
responses and every model duration. The shortened schedule takes `M`.
Since waits in a chain are disjoint, they lose at most the total idle
time, `G − S`. The retained wait is thus at least `S`, and all of it
is hidden. The preceding inequality forces it to equal `S`.

| Depth | All waits retained | Best possible exclusion of idle waits |
|---:|---:|---:|
| 1 | 4.12% | 8.62% |
| 2 | 5.37% | 10.95% |
| 4 | 6.46% | 12.90% |
| 8 | 7.16% | 14.10% |
| Unlimited | 7.32% | 14.36% |

Each row can retain different portions of the same waits. The right
column is a mathematical maximum, not a classification of actual idle
time. Starting a new chain can only discard opportunities for overlap.

## What this rules out

[OpenAI's WebSocket mode](https://developers.openai.com/api/docs/guides/websocket-mode) supports independent lanes sharing a completed parent. For an experiment with storage off, leave the parent available until the fork reports `response.in_progress`, and budget for replay if the connection-local state is unavailable. This is distinct from prompt-cache discounts. The API does not make branch generations free or ensure a guessed tool result matches. No hosted fork was run here.

[IdleSpec](https://arxiv.org/abs/2605.22154) studies planning while awaiting observations. [AOSpec](https://arxiv.org/abs/2608.00881) and [TomasuLLM](https://arxiv.org/abs/2609.38201) go further by moving actual tool work. [PASTE](https://github.com/shivankarnitish/paste-agent/tree/64d8eb434860cab23a3d1c23bf7f283b3c4f45dd) predicts tool calls. Those interventions can change the critical path itself. The bounds here do **not** apply to speeding up model generation, eliminating calls, speeding up a tool, starting real tools before validation, parallel independent branches, or a service dedicated to selected long waits. They do not bound tail latency on individual tasks.

For this workload, saving 20% requires a change in the work itself or its
dependencies. Verification, discarded guesses and reconnects can only
reduce savings if other work stays fixed.

## Original workload

The historical mode `python3 -B overlap.py <private-session-database>`
requires the original schema and date window. The database and individual
histories are excluded. The public checks verify aggregate arithmetic
and the scheduling result. They cannot reconstruct the recorded events.
No model answers or patches were generated or evaluated in this study.
