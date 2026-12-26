# ATIF mapping for the 40-task transfer

26 December 2026. The [fixed rule](protocol.md) is unchanged. The following
mapping was determined using the 11 development task names in
research-frontier/dev.txt, SHA-256
989a38f42eca3323a32ff048d4179a24c4ad871a54a01e1f6cad569eca656521.
All 55 Astra development slots were used for layout counts only.

Read agent steps in stored order. Process the tool_calls in a step before
the observation.results array attached to that step. Match tool_call_id to
source_call_id, unique within each trial, and use function_name to retain
only the two shell tools. Parse content in stored result order with the
same two header formats as Zero2Repo. The order reflects the release and
may differ from completion order for concurrent actions. Count missing,
unmatched or repeated IDs and ignore ambiguous matches. Among development
shell results, 2,308 had direct exit headers, 129 wrapped exit headers,
1,410 running notices and 9 other formats. No new pattern is needed.

Use the original test-task order. The following SHA-256 values pin the
official trial metadata projections and the session identity ledger.
Restrict each to the selected Astra UUIDs. Normalize the documented openai/
model prefix only. Cross-check raw digests, agent/version, ATIF header and
model names on agent steps. Preserve the original job even for any
mismatch, flag it and show the complete consistent-task subset separately.

```text
e5532e8f5a9932fd7b06d6721054e834e8442757b72c800fd0804b3f627dcd09  research-claude-bench/test.jsonl
d31cd8145826948fc47593ff50ae628e657579330d3f12f76552e6a3c47fa3e4  research-claude-bench/test-details.jsonl
9ccda45d18a230d07e69b8a08ef3b3fc88362b36bf53b11c8c7488d7d053a9d7  research-frontier/identity-test.jsonl
```

No development grades or exit values were needed for mapping. The observed
shape counts carry no information on the direction of the test comparison.
