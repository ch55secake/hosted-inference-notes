# Hardware and time allocation

26 December 2026 UTC, before local inference and any scoring of the
ranking conditions. We tried the first eight scheduled requests on a
[separate CUDA device](../research-colab/README.md). We kept the timing
and length records for those eight requests. We did not inspect their
selected rows or compare them with the patch targets. All reported
ranking comparisons are fresh local runs, including those two issues.
The [protocol](protocol.md) remains fixed.

Our available time is limited. Prioritize the complete 7B primary
comparison on all 201 repositories. The transfer comparison uses a
separate model on the same repositories. Start it only if at least
23 minutes remain in the measurement window when the 7B run ends.
Decide from the clock before examining the primary scores. Only
report a comparison if all 804 requests on that model finish.
No pilot or partial result substitutes for an unmeasured condition.
The measurement window closes at 05:18 UTC on 26 December 2026,
leaving time to verify the collection.
