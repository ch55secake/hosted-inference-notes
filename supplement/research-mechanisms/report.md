# Can a wrong program tell us which fix is right?

**26 December 2026 · [Paper 11](../../pdf/11-rejected-program.pdf).** A failed hosted answer sometimes conveys the one fact needed to choose a correct edit. On archived GPT‑4 mistakes, even a selector with access to hidden grades could save at most **6.24% of end-to-end calls per joint solve** by replacing retries on nonempty lists. The main limit was how rarely the right program was among the choices.

## The mechanism: use behavior as the address of a patch

Make a local list of one-expression or one-statement edits that pass the available examples. Perturb the example inputs, without labels. Keep only inputs where the survivors disagree. The vector of results on those inputs is an address for each edit.

An ordinary hosted completion supplies **many answers for the price of one**: run it on those inputs even if it failed the examples. Pick the surviving edit with the fewest disagreements. A shorter variant would ask for just the result on the input separating the most pairs. I tested that lookup by executing archived answers and bounded it with a perfect choice of answer. No live short-answer quality is assumed.

* **When it worked:** HumanEvalFix #74 asks for the list with fewer total characters, preferring the first on ties. A GPT‑4.1 nano repair failed four of five examples. Of 32 new inputs, only two separated the three surviving edits. Both were six-character ties. The rejected program chose the first list twice, identifying the right branch.
* **When it hurt:** on #80 the rejected program answered all four distinguishing inputs incorrectly. Following it displaced a correct edit.

Across five hosted models, **186** compilable, visibly failed repairs had a local alternative, covering just **31 distinct bugs**. First passing edit: **109** joint successes. One question: **113**. Whole vector: **116**. Perfect list choice: **150**. The seven net gains over first passing came from wins on three bugs and losses on one, repeated across runs and models. On the harder transfer test, after a retry still failed, first passing and vector lookup both solved **2/42**.

## The falsification

I replayed 875 starts on 175 [APPS problems](https://arxiv.org/abs/2105.09938) with [archived GPT‑4 programs and retries](https://github.com/theoxo/self-repair/tree/fcda7a193a732d89fc1f610074c719682228fbc4/paper/data/apps). Expose three examples. Of 875 starts, 445 failed them. A fresh sample on failure added 51 solutions to the initial 379. A saved feedback repair where available did worse: 413 total versus 430. Success requires the visible checks and all retained withheld checks.

| Local search on the 445 failures | Edits tried | Lists found | First solves | Best possible one answer¹ | Any correct edit | Fresh sample on these same lists |
|---|---:|---:|---:|---:|---:|---:|
| Up to 192 edits | 80,840 | 62 | 9 | 10 | 11 | 16 |
| Entire grammar | 222,448 | 76 | 10 | 12 | 15 | 18 |

¹ First edit per distinct answer to the chosen question; an oracle picks the best bucket. Only **7 of 76** full lists mixed correct and incorrect edits. On 61, every edit was wrong. No surviving APPS edit timed out in withheld grading.

**Which retries would an oracle buy?** The full list and retry both won 10 times, only the list won 5, only the retry won 8, and neither won 53. Fix the first calls and keep the original retry policy when the list is empty. Taking the best local edit on every nonempty list uses 1,244 calls for 427 solves. Paying for one of the eight retry-only wins adds one call and one solve. No other paid retry can improve the result.

Buying `r` of the eight gives `(1,244 + r) / (427 + r) = 1 + 817 / (427 + r)` calls per solve. This decreases with each purchase. The best choice is to keep all eight. A second calculation enumerates all attainable pairs of call counts and solve counts and finds the same minimum.

| Accounting | Calls / solves | Reduction per solve | Retries / extra solves | Reduction per extra solve |
|---|---:|---:|---:|---:|
| Retry on failure | 1,320 / 430 | — | 445 / 51 | — |
| Oracle counting each retry | 1,252 / 435 | 6.24% | 377 / 56 | 22.85% |
| Waive the eight retries and keep their wins | 1,244 / 435 | 6.84% | 369 / 56 | 24.48% |

The final row is an unattainable relaxation. The two columns on the right treat all first calls as sunk. At five new wins, a 20% end-to-end saving would require skipping **252** calls. The oracle skips 68. Actual agreement skipped 31 of 445 retries with zero net additional solves.

## What a user would get

The fast path skips generation on [HumanEvalFix](https://arxiv.org/abs/2308.07124), or the retry on APPS, only if all survivors agree on the probes. A singleton qualifies. Otherwise use the ordinary visible-failure retry. Primary capped run; cells are **joint solves / calls**. The three archived Claude outputs were identical per bug, so shown once. Injected bugs also had to pass [HumanEval+](https://github.com/evalplus/humanevalplus_release/releases/tag/v0.1.10) checks on 123,432 distinct non-example inputs across the suite.

| Policy | Claude Sonnet 4 · 164 injected bugs | GPT‑4 · 875 natural starts |
|---|---:|---:|
| One answer | 137 / 164 | 379 / 875 |
| Retry on visible failure | 137 / 172 | 430 / 1,320 |
| Take first passing edit | 124 / 74 | 423 / 1,258 |
| Require exactly one edit | 135 / 134 | 428 / 1,301 |
| Require behavioral agreement | 133 / 101 | 430 / 1,292 |
| Use vector only after final failure | 140 / 172 | 432 / 1,320 |

Agreement lost four Claude solves (−2.44 points; paired task-bootstrap 95% interval −7.32 to +1.83). On APPS it added two and displaced two (0.00 points; −0.46 to +0.46). **Wrong answers that looked green rose from 67 to 86.** Waiting until the last failure raised that count to 107 for two extra solves. First passing achieved the same late recoveries.

The best narrow result was on weaker models. GPT‑4.1 nano plus vector rescue got **337/492** versus **305** with a fresh retry, but simple first passing already got **331**. On GPT‑4o the same comparison was **376 / 320 / 375**. The [archive](https://huggingface.co/datasets/WhyDoYouCare/HumanEvalFixPredictions/tree/7b3941e2196a1eaf97977e2584598db3d8f0ebb1) contains 402 incomplete Gemini answers; restricting to its 90 compilable starts shrinks the rescue gain from 150 to six.

**Measured vs modeled.** Capped search including probes took a median 9 ms per triggered injected bug and 110 ms per triggered APPS start; full APPS search consumed 280 summed seconds. Under the [cost assumptions](reproduce.md), agreement cut modeled APPS cost per solve from $0.0642 to $0.0629 (**2.0%**). Median latency fell 10.43→8.52 s as the single-call share crossed 50%, but p95 rose 16.88→17.21 s and total seconds per solve fell only 1%. A paid cache write cut savings to 0.93%; the cheap short-patch stress case **cost 12.1% more**. Even the free-choice, full-grammar cost ceiling was 6.96% in the base scenario. On injected bugs, requiring a singleton saved 20.2% versus Claude retries, just 16.3% versus one equally successful call. These are scenarios, not endpoint measurements.

**Next test:** change how the list is made. On 100 new reproducible repository failures, have one ordinary completion emit an executable patch with two or three explicit uncertain expressions and alternatives. Locally test their combinations. Compare with an ordinary short diff, fresh retry and first passing, with the same tests and budget. Measure how often the combinations contain a correct edit the direct answer missed **before** paying to improve selection. Stop if even the free-choice bound misses 20%; require comparable hidden quality and no higher median latency.

[Sources, prior overlap and reproduction](reproduce.md) · [Pre-score design](protocol.md) · [Numeric results](results.json)
