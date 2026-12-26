# Paper 32 task reservation

2026-12-26 12:40 UTC. TestSuiteBench public releases by Kazuki1450. Before
inspecting the values of any per-instance grade or any pairing of grades with
costs, reserve projects by owner. Use the first field of the case identifier
before the first double underscore, lowercased in ASCII. Let H be the unsigned
big-endian SHA-256 digest of the ASCII string `wp32-effort-owner-v1`, a NUL
byte, then that owner. Development if 3 H < 2^256. Hold out everything else.

All models, effort levels, code-generation and test-generation runs for the
same owner stay together. The four GPT-6.3 Astra manifests list the same 165
project keys in the same order. The SHA-256 of sorted ASCII keys, separated
and terminated by LF, is
`8ccffad1bc24fd5c339518ab1e5c6994cdabba99ce18abbc235ec072a6da77b3`.
There are 55 development projects from 52 owners and 110 held-out projects
from 102 owners. Use this partition for all TestSuiteBench follow-ups here.
There is no split by success, completion time or number of tool calls.

Prior exposure during source discovery includes public release descriptions,
the high-effort Astra README's corpus mean scores and the high-effort Opus
table's corpus mean scores and costs. The first alphabetical project was used
to check prompt identity, fields, counts, usage and identifiers in the four
Astra and three Opus trajectory samples. It falls in development. No row-level
grade values were inspected. Hashing files, reading CSV headers and counting
metadata fields are distinct from opening the held-out outcomes. Report these
prior exposures. Keep outcomes in local private scratch and publish only
aggregates. Specify the routing rule, target and controls before any held-out
scoring.
