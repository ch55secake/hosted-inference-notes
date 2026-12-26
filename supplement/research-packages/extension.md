# Wider behavioral check for paper 43

This is an exploratory sensitivity analysis. The coordinator had seen
the planned results and all original examples before requesting more
tests. The experimental allocation, 72 candidate edits, receipts,
release modules and primary results are fixed. The primary analysis
does not change. This note precedes assessment on the extra checks.

Give a different author in a fresh context each of the three original
package fixtures with access by instruction to only its `.py`, `.zip`,
`.md` and `.json` files. Authors receive the issue, original tests and
released sources. They receive no agent edits, allocation, results or
failure hints. Request 24 more examples on each issue, including edge
cases, composition and preservation. Use bounded iteration and ordinary
public behavior with deterministic representations of values and
error messages. Require at least one original versus release difference
and one preserved example per issue. Check each variant twice.

Freeze the additional tests before running them against the 72 edits.
Evaluate all submitted repairs with the same environment and 25-second
limit. Count an additional mismatch whenever the observation differs
from the unmodified release. Report the numbers passing all 36 checks
per issue, the number reclassified, the corresponding interaction rate
and whether repeated attempts still have matching grades. Any external
or release-specific limitation should be made explicit. Keep all cases
regardless of direction. This is a challenge to test coverage on the
same repairs. It cannot serve as a fresh trial of the interaction effect.

Also describe how sensitive the observed effect is to dropping each
source file, removing the single grade-changing issue, counting only
reads, omitting rejected operations, or considering total bytes per
pass. Give a separate balanced randomization check of the operation
count alone. All additional comparisons are exploratory.
