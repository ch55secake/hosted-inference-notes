# Amendment to schedule 3 in the protocol for paper 26

26 December 2026 UTC. During the one-thread evaluation, before inspecting the
test measurements, a synthetic differential test failed on the formula in
schedule 3 of [the plan](protocol.md). It generated actual lists of token
identifiers for every prompt and compared each with the previous reusable
prefix. The other two schedules passed. The primary comparison only adds
wrapped event lengths. It does not use any scheduling arithmetic.

In the first changed prompt the old cached suffix loses h tokens, where
h = L + 1 + intervening prelude + assistant header. The new prompt is D tokens
shorter than before, so only h − D additional fresh tokens are processed.
This first change saves D − 0.9h units. Each subsequent request saves 0.1D.
Replace schedule 3 for changed events with r at least two by

    D + 0.1(r − 2)D − 0.9h.

It is zero for r below two and for unchanged events. The original expression
0.1(r − 1)D − 0.9h undercounts savings by 0.9D, which may have either sign.
For example, r = 2, D = 20 and h = 100 imply 80 more fresh tokens and 100 fewer
reused tokens. At the specified weights this costs 70 extra units. The
original calculation charged 88.

On the development split this changes the range policy's one-request-late
saving from −239,221.5 to −164,684.4 weighted units. Both are losses.
[policy.py](policy.py) preserves the original and [accounting.py](accounting.py)
retains it as planned_late10 alongside the corrected late10. Aggregate results
will show both. [test_features.py](test_features.py) verifies the corrected
expressions across 250 synthetic histories for all three schedules, including
overlapping turns, larger and smaller records, partial common prefixes, and
unchanged histories. No encoding decisions or other protocol items change.
