## Pre-score design · 25 Dec 2026

Question: can a hosted model transmit a program by its behavior rather than
serializing a whole repair? Use only an ordinary completion. Form a local list
of nearby programs that pass the visible checks and give each a short address
(outputs on inputs which distinguish list members). A rejected completion can
still transmit an address. Can the list replace a call or a retry?

* Inputs and sampling fixed in `prepare.py`. Use all 164 Python HumanEvalFix
  bugs × five hosted endpoints × three starts, rotating the next run for
  a fresh second attempt on visible failure. Six have no visible tests:
  always call, no local edit or visible retry there except invalid code.
  Primary comparison: Sonnet 4 (fewest malformed answers, most complete
  coverage). Report each model and executable-only stress check separately.
* Transfer: GPT-4 APPS standard I/O, 175 problems, five deterministic disjoint
  start/retry pairs per problem. First three tests are public for this replay.
  Score all remaining short distinct inputs. Secondary stress baseline: use
  a saved feedback repair instead of the fresh draw when its archive error
  first occurred within the first three. No assumption of exchangeable retries
  or identical harnesses.
* Search only on red (source fails on HumanEvalFix; first answer fails on
  APPS). `decoder.py` fixes the one-slot grammar, order, cap 192 and up to
  32 unlabelled perturbations. First visible survivor is representative.
  Compare cheap tier only, first, syntactic singleton, one behavioral class.
  For ambiguous lists test nearest-address projection of the model answer
  (ties first) and one maximum-separation question. Test recovery after
  visible failure vs retry, plus rescue after the final failure. Also
  compute *infeasible* best member and best single answer ceilings.
* Keep all choices blind to reference code, test labels, archive correctness
  and withheld cases. Evaluate HumanEvalFix against the packaged tests and
  independently sourced HumanEval+ v0.1.10 NoExtreme base + extra inputs,
  removing exact repeats of visible inputs from the latter. APPS whitespace
  token comparison. Report both blind-only and joint (visible + entire
  withheld audit) outcomes; compare displaced wins and losses, not just calls.
  Resample whole tasks for paired uncertainty. No tuning against outcomes.
* Decision hurdle: at least 20% lower all-in cost per joint solve, at most
  2 percentage points lost, no higher median latency, versus competitive
  ordinary retry on both suites. Report the single-call frontier as well.
  Paired replay is a screen, not a claim about current endpoint quality.
