# A secondary queue for five inspections

26 December 2026 UTC. The aggregate BM25 and clipping results are
known. No local ranking calls for this study have been issued. The
main endpoints in the [original design](protocol.md) are unchanged.
The extra contrasts below are descriptive.

Asking for scores need not surrender all five inspection positions
to that question. Can a controller improve on the zero-call lexical
search while using less than one model request per issue on average?

1. Walk the top five short-view model scores and the top five BM25
   rows in pairs. Visit the model row first in each pair, then the
   lexical row. Discard repeated rows, stopping at five. Neither input
   ranker can produce fewer than five unique addresses. Model calls
   always cost the complete short score request, including on a miss.
2. For the selective version, examine the five BM25 rows before any
   call. If at least three, including the leader, lie within five
   original source lines either way of that leader, treat the location
   as concentrated and inspect the five lexical rows alone. Otherwise
   ask the model once and use the interleaved list. The threshold is
   a heuristic, without prior fitting. A file with no surviving target
   in the shortlist still counts.

Count hits, total model calls and input and output units, paired
wins and losses, and the gain in hits over lexical search for each
rule. Give a paired 95% interval on the hit difference by the same
10,000 ordered draws and seed as in the main study. Show both cohorts.
Compare to pure short scores and to interleaving on every issue.
Report all rules including when the lexical control wins. A request
suppressed in this analysis is a replay decision. Every model
condition in the main experiment is still measured.
