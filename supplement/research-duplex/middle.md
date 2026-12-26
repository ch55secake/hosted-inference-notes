# A missing intermediate setting

26 December 2026 UTC. Exploratory control after inspecting the full
main comparison, before measuring the following condition. The folded
shared level 3 stream used 191,963,181 bytes and took 11.57 seconds.
The folded split level 9 stream was smaller at 186,179,196 bytes,
with processing time of 16.23 seconds. The original split level 5
had already beaten shared level 3 on untransformed data.

Could simply combining this intermediate level with the line transform
beat the more complicated two-way scheme on both measures? Add folded
split level 5. Repeat the split level 3, 5 and 9 pairs with and without
folding and shared folded level 3, with the same records and timing
scope, in a new order using the seed prefix `261225/check/`. Require
the six repeated byte counts in each direction to match on every issue.
Use a separate check that explicitly joins both histories into one
Zstandard stream as a byte oracle. It is a check on compressed lengths
and the recovered bytes, outside the timer. Use no timing as a filter.

Report the result on all 4,701 issues. The selected comparisons include
each pair at a fixed level and shared folded level 3 against the added
control. Preserve all earlier endpoints. A second time observation on
the same machine under changing load is a sensitivity check. This
uses the same cases and is not a fresh replication.
