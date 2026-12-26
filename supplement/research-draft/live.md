# Format choice before the held-out next-action test

26 December 2026 UTC. This follows [the pilot design](design.md).
The [pilot](pilot.sha256) used the same wrapped tool call for both local
models. We have completed all 192 pilot requests on 24 development
repositories. We have generated no answers on the 192 evaluation contexts.
These contexts remain a subset of the historical test split, whose
aggregate next-action counts are already known.

## What the development calls changed

The 7B reader did not emit the wrapped call in any of its 24 direct
greedy answers. Verifying that draft saved no decoding and took 2.54%
longer in total. On reviewing the development serializations we found
a common reply containing the same JSON object without tool tags.
The 4B reader used the wrapped form on 13 of 24. The development
results are in [the 7B ledger](timings-dev-7.json) and [the 4B
ledger](timings-dev-4.json).

The held-out study makes one format choice per model, fixed before any
evaluation request. Count exact matches of the entire candidate including
the stop against the 24 direct greedy answer digests. Compare the original
wrapper with bare JSON in exactly the same spacing. Use the more frequent
of the two, retaining the original on a tie. This is a pilot-informed
implementation change. It does not change the question, selected path,
candidate tool, task, prompt, method order, token limit or scoring rule.
The host never sends the candidate as part of the model's input prompt.
No call is executed. The trial measures returned tokens and time. The receiving
application may or may not parse a particular reply.

| Reader | Wrapped matches | Bare matches | Form fixed for test | Prefix tokens | Median total draft |
| --- | ---: | ---: | --- | ---: | ---: |
| 7B | 0 | 14 | Bare | 15 | 33 |
| 4B | 13 | 0 | Wrapped | 17 | 36 |

[forms.py](forms.py) reconstructs the choice from development-only
digests. It also verifies the [input fingerprints](final/preflight.json)
for both serializations, the unchanged original prompts and the fact
that the static draft is a true prefix. [live.py](live.py) passes the
chosen serializer and its fingerprints to the unchanged pilot decoder.
[The checker](timing.py) validates the corresponding record set.

## Keep the one-logit minimum margin

The 4B development block agreed with its full proposal at all positions
on 14 cases. Three had a minimum logit gap of 0.25. On one of those
three, the direct serial decoder returned different tokens. The original
one-logit threshold rejected all three. Full verification agreed with
serial generation on all 24 development cases, saving 18.63% in total
on this reader. This is a concrete example of numerical disagreement.
It cannot establish that a particular threshold makes agreement universal.
The [regression test](test_forms.py) reproduces the discrepancy.

The primary reader remains the 7B model. Require exact agreement with
serial output on every evaluation context and a strictly positive lower
endpoint on the paired reduction in total time specified in the design.
State all library disagreements and all rejections. No evaluation context
influences serialization, threshold or inclusion after this record.
