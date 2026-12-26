# Transfer when the path comes last

26 December 2026 UTC. Secondary plan written after the paper 22 evaluation
and before inspecting the new cohorts' messages for this comparison.
The alternative fallback was discovered by analyzing the main evaluation
set. The new comparison tests that choice on different repositories.
Earlier papers studied other transitions in the external collections.
There is no outside registration.

## Separation

Use only the two local, pinned Open-SWE-Traces first shards for Qwen3.8
Flash Next on SWE-rebench-v2 at medium reasoning effort. One shard is
OpenHands and one SWE-agent. Each has 2,500 rows. Exclude the union of
lowercased repository names and, independently, the union of lowercased
issue identifiers from the entire main archive selection and the first
120 rows of either external shard. Earlier work used those initial rows
to understand the wrappers. For this follow-up, only the excluded
repositories were inspected for field order and receipt format.

Metadata establish 1,610 distinct remaining issues in each harness, from
900 and 889 repositories respectively. Across harnesses there are 1,258
repositories and 3,046 issues, with 174 repeated issues. Report the
harnesses separately. Never assume two independent replications.

## Ordered argument prediction

Only the first tool call in an assistant turn can trigger. Its function
must be str_replace_editor. Parse only the first two JSON argument pairs
in stored order. Do not look at subsequent keys, values, calls or receipts
before choosing the drafts. Keep all triggers, including malformed tails
and multi-call turns. These data have no original generated tokens.
Assess ordered argument strings without making a token or speed claim.

The main transfer trigger is command equal to str_replace followed by
a string new_str. In excluded rows this often led to old_str and then
path. Since the path has yet to appear, guess the path of the most
recently observed numbered display in this trajectory. Retrieve from all
earlier separate numbered displays of that guessed path. Abstain if
there is none. Unlike the main archive there is no matched tool ID on
the observations. Require one adjacent request, a tool result and
the literal path-specific header. Normalize CRLF in these receipts and
allow the SWE-agent OBSERVATION wrapper. Use the primary history types
and numbered row rules. Do not use creations or stitched text.

Compare three rules on the same evidence. The original primary and fixed
policies are those of [the main protocol](protocol.md). The alternative
uses the primary interval whenever both boundaries match. Otherwise
use the fixed-width proposal, clipping to the available display as usual.
Before scoring, fix the old string and path together. Count only an
exact raw string match of old_str and path in that order with no other
arguments or further calls. Do not normalize the argument values.
Also count the corresponding path then new_str trigger from the main
study and check the ordered old_str then str_replace command if present.

In a separate **diagnostic**, allow the actual path from the remainder
of the call to select the prior displays. Use the same cases, methods and
target shape. This is retrospective and cannot predict the missing path.
Give it no operational credit.

## Endpoints

For each harness count every assistant turn, turns starting with an
editor and with a replacement, the two prefix counts, the guessed path
coverage and correctness, attempts, matches and retrospective diagnostic
matches. Primary transfer contrast is alternative minus original matches
per command-first trigger. Also report alternative minus fixed, individual
rates and the path-known diagnostic. Use 10,000 paired resamples of all
repositories in each harness with replacement, Python Random(261223)
and choices on clusters sorted by lowercase repository digest. Pool
counts within draws and report central 95 percent marginal intervals
(order statistics 250 and 9,750), noting undefined draws. No grading
of patches, current receipts or issue outcomes. The only data released
from the comparisons are ordinals, counts, indices and flags.
