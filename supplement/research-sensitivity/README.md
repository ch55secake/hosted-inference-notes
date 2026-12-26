# Can a fast verifier survive a change in workload?

Secondary analysis specified on 26 December 2026 UTC while collecting
first responses for paper 18. We know the development evidence for
[paper 19](../research-draft/live.md) and [paper 20](../research-retry/live.md).
We have no evaluation calls from either new timing comparison. Keep
their primary tests, thresholds and full sets of calls fixed. These
diagnostics never repair the main result after a disagreement.

## How much repetition is enough?

For a given verifier and its own reference decoder, let `h` be the
mean time saved on the pairs where the full proposal is accepted.
Let `m` be the mean cost added on all other pairs, including ineligible
ones. At acceptance fraction `p`, the mean saving under fixed
conditional means is `p h − (1 − p) m`. When both groups are observed
and both quantities are positive, crossing `m / (h + m)` is sufficient
to break even on time. Other cases are reported as observed costs.
The calculation holds the within-group lengths, delays and hardware
fixed. A different model or application can change those quantities.

We sum whole call times, including rejected drafts and all prefills.
We also calculate the saving if both arms had spent exactly the
reference prefill time. Check order effects separately for contexts
where the verification arm ran before its control and those where it
ran after. Show the first and second halves of the acquisition order.
Give a sensitivity dropping the largest 5% of paired absolute time
differences (rounded upward), with ties resolved by earlier collection
order. It is descriptive. Every pair remains in the primary study.

## How often could a complete match mislead?

Compare output token sequences by digest, text, stopping status and
length. Among blocks matching their draft, separately count those
whose proposed sequence would disagree with the reference, allowing
minimum gaps of zero, 0.25, 0.5, one and two. This requires the full
candidate including stop. These are decisions observable in the
recorded blocks. We neither measure timing for other thresholds nor
predict what a new fallback would output. Report actual disagreements
on both acceptance and fallback paths.

For zero observed disagreements in `n` trials, the one-sided 95%
binomial upper limit is `1 − 0.05^(1/n)`. Evaluate it both over the
whole comparison and over accepted drafts when the denominator is
positive. Independent exchangeable trials with fixed disagreement
probability are an assumption. A shared implementation defect can
invalidate it. No observed sample can prove equality on future
contexts or devices.

The [counter](stress.py) is independent of the primary estimator and
imports no model or archive package. It reads only the text-free records
and compares totals against the two original reports. To check the
known 4B development mismatch and the synthetic edge cases, run
`python3 -E -s -S -B test_stress.py`. Use `python3 -E -s -S -B stress.py 19`
or `python3 -E -s -S -B stress.py 20` with the corresponding observations.
