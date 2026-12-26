# Study 27 · Can extra examples prevent a bad local sign-off?

26 December 2026 UTC. This is a repository record without independent
registration. The design follows study 24, whose grades and behavioral
control informed this choice. We have checked database schema, query
plans and the count of training groups. We have not screened or evaluated
the new examples or submissions for this study. No model is called.

## Question

A local repair accepted on four examples can be wrong on other inputs.
Suppose the agent may obtain up to eight validated examples from a
different pool before deciding whether to request help. Compare checking
fresh examples with repeating the same number of displayed checks.
Does one numerically unusual input catch more errors than the first
randomly ordered input?

This is a study of local proposal screening. The retained counts are
opportunities to omit a request under a hypothetical one-request fallback.
No fallback is observed. Do not infer end-to-end solves, displacement
of a correct rewrite, net savings or the cost of acquiring test labels.

## New problems and three disjoint sets

Use RunBugRun v2 in the local read-only SQLite reconstruction. Start from
the active Python training problems in the same digest order as studies
15 and 18. Exclude the first 816 groups examined in the study 18 screen
and all problems enrolled in studies 15 and 18. Also reject previously
enrolled record IDs, stripped source duplicates, and normalized statement
duplicates. Block the cleaned statements and the sources of the first 48
active Python submissions in digest order for the entire excluded
training prefix. Block newly enrolled sources and statements within the
new study. Compare statements after whitespace and case folding.

Retain the first 256 eligible remaining problems, or all if fewer.
Use one submission per problem, the first qualifying one among at most
48 in the existing digest order. Use study 15's exact scope and statement
filters, eligibility worker, source length and submission exclusions.
Each accepted faulty source must run on all four displayed examples
and be wrong on at least one.

Use the same case cleaning and deduplication as study 15, ignoring
whitespace between tokens, rejecting conflicting answers, and requiring
at least 20 distinct valid input sequences per problem. Keep the original
four displayed pairs chosen by study 15's rule. In the remaining pool
sort inputs by SHA-256 over a fixed study string, the problem ID and
the canonical sequence of input tokens. Take the first eight in that
order as the review pool. Keep every other pair for the final audit
in its existing database order. This leaves at least eight final audit
inputs. Test inputs need only be distinct within each problem.

The enrollment program has to read expected results for cleaning,
including collision checks, and to write the separate packets. No
review performance, reserved performance, reference code or model reply
can affect enrollment. Hash all three private packets and publish an
ordered membership and input-choice ledger. Each proposed single-review
index is determined from inputs before review grading.

## Locked proposal rules

Use the unchanged study 18 Python workers. For the original source and
four displayed examples run a one-second local search over at most 192
single-slot edits, with 25 ms trials and a clean-search requirement of
no recorded timeout or abort. Only the first surviving portable Python
spelling may be proposed. Confirm in a new interpreter with all four
displayed examples and 250 ms, requiring the same spelling up to trailing
whitespace. An empty or unclean search or a failed confirmation never
skips a request.

1. **Unique** permits only one survivor.
2. **Probe** is primary. Keep Unique. For more survivors require the
   independently measured behavioral condition from study 24, with
   15 ms trials, up to 32 unlabelled probes, no reported timeout, equal
   survivor count, at least one probe and just one behavioral class.
3. **All** permits every clean multiplicity and applies the same
   confirmation. It is a secondary comparison with higher exposure.

No local worker receives review examples as part of a search. Keep all
starts, including abstentions and failures. Before opening the labeled
review packet, close a digest over the local proposal decisions and the
identities of proposed programs. The recorded spelling cannot change.

## Review choices

Use the same isolated 250 ms confirmation worker on exactly one pair
per new process. An execution error, visible failure or spelling change
vetoes local acceptance. Each policy stops at the first veto. Run the
union of measurements for all confirmed All proposals in enrollment
order. Obtain eight displayed repeats and eight fresh checks per such
proposal, even if some policies would have stopped earlier. Interleave
the two sources by position, with displayed first at odd positions
and fresh first at even positions (one-based). The choice of order does
not depend on results. Each policy is charged the workers it would need.

- **None** keeps the once-confirmed proposal, paying no extra checks.
- **Repeat 1, 4, 8** use prefixes of the displayed order cycled twice.
- **Fresh 1, 4, 8** use prefixes of the review order.
- **Diverse 1** picks one review input that maximizes its minimum
  numeric distance from the four displayed inputs. Each whitespace
  token consisting of an optional sign and one to eighteen ASCII decimal
  digits gives a signed integer. Features are the counts of integers,
  zeroes and negatives, then the minimum, maximum, first and last
  integer, using zero for missing values. Sum
  `abs(x-y)/(1+abs(x)+abs(y))` over corresponding features, using exact
  fractions. Break ties by earlier review index.
- **Longest 1** picks the largest whitespace-token count, breaking ties
  by earlier index. This is a simple input-only alternative.

Fresh 1, Diverse 1 and Longest 1 see just one review label. Both latter
policies can inspect all eight candidate inputs. Record the time to
choose the index separately and charge it for evaluating an eligible
proposal. Also compute the expected effect of one uniformly drawn
review index by averaging over the eight measured outcomes per problem.

Close and preserve a text-free record of all review choices, checks,
costs and routes before any evaluation against the reserved packet.
Do not change a plan using the final audit. No alternative solution is
chosen after a veto.

## Audit and analysis

After the commitment, grade each distinct confirmed proposal on its
problem once at a one-second budget for all final cases, using the same
restricted audit as study 18. Repeat at two seconds without changing
any visible or review choice. Evaluate even rejected proposals in this
offline audit. A retained proposal failing the final suite is called
a false acceptance. A rejected proposal passing it is an audit pass
vetoed, even if a review case exposed a real discrepancy. The final
audit is an imperfect reference and cannot overrule the review result.

The primary contrast is Fresh 8 versus Repeat 8 for Probe. Predict a
positive lower endpoint for the paired interval of
`100*(false_repeat8 - false_fresh8)/all_starts`. To avoid declaring
universal refusal useful, also require Fresh 8 to retain at least 90%
of Repeat 8's audit-passing approvals on the observed sample, with at
least one reference audit pass. This threshold is an illustrative
criterion and does not establish population noninferiority. Report
discordant cases and an exact two-sided paired sign test for the
false-acceptance difference. The separate, directional secondary
prediction is that Diverse 1 will catch more final-audit failures than
Fresh 1 under Probe. Compare all controls and both additional proposal
rules irrespective of the result.

Count every retained approval, false acceptance, vetoed audit pass,
vetoed audit failure, and review worker. Report both marginal and
cumulative yields, residual error among retained proposals, timeouts,
and elapsed local, selection and review costs, charging every reached
search, probe, confirmation and extra check. Keep data construction,
enrollment screening, logging, study-only extra workers and audit time
separate. Report the two-second sensitivity for all policies.

Use 10,000 paired whole-problem bootstrap draws with replacement from
the complete enrolled sample, Python random.Random(261227).choices,
same draws for each policy. Use ordered values 250 and 9,750 for
marginal 95% percentile intervals. Do not report an interval for a
ratio with any undefined draws. Report exact two-sided 95% binomial
limits for the conditional risk among retained approvals and the
one-sided 95% upper limit for zero events. Give no ratio on an empty
denominator. Intervals are descriptive and assume comparable independent
problems. No adjustment for multiple secondary comparisons. Label any
further analyses exploratory.
