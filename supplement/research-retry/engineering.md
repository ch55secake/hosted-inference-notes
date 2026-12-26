# When a retry repeats the failed program

26 December 2026 UTC. The [historical comparison](history.py) is
exploratory. It uses [paper 15](../research-splice/protocol.md) and
reveals a reason to revisit verification after [the filename
experiment](../research-draft/design.md). The 7B model returned an exact
copy of its failed response on 137 of 180 RunBugRun retries and 15 of
21 HumanEvalFix retries, despite explicit evidence of failure. Every
one of those copies failed again. The [numeric records](prior.json)
include all feedback calls and count the proportion of retry time and
output spent on these repeats. A different prompt could induce less
copying.

## Can the model recognize those replies quickly?

Use paper 15 as engineering data. Every retry prompt is known. Verify
the prompt fingerprint, token count and original completion digest.
Construct the proposed reply by encoding the **entire previous assistant
text**, including any wrappers, and appending the model's end-of-message
token. Do not normalize program text. Require a nonempty answer, exact
decoding, no internal stop and at most 512 tokens including the stop.
When any check fails, give up the shortcut. Exactly 200 of these 201
historical responses admit a candidate under this rule.

Use [the original model](../research-address/model.sha256). Prefill
the new request except for its last token. A single causal forward pass
on that last token followed by the proposed answer without its stop
yields one prediction per proposed token, including the stop. Compare
every argmax, and retain the smallest gap between the two leading logits
after normalization. Roll the cache all the way back to the prefix.
A possible implementation can return the unchanged answer only if the
entire block agrees and the minimum gap meets a fixed threshold. On
a miss it will generate the full answer from the same prefix.

Use margins of 0, 0.125, 0.25, 0.5, 1 and 2 to [compare](calibrate.py)
against historical completions. The pilot supplies no latency result.
It sees no answers from [paper 18](../research-gate/protocol.md). A
separate, paired live study will specify a margin before generating any
new retries. Margins are an empirical guard against floating-point
changes across kernels. A high historical agreement rate does not prove
exactness in a different run.

The selected four-bit model and its weights stay local. A check reads
the answer as data. It executes no programs. An early return reproduces
a known rejection, so we will also investigate making a different
proposal when this happens. Any new program will need fresh checks.

## Check the retrospective counts

Run here with Python 3.11 or later. The small MLX test is optional.
The data are the public answer digests and costs in the earlier
experiments. Repetition is tested on the raw reply. The parser-level
comparison checks the digest after removing an optional code fence.
Intervals resample all retries of a problem together 10,000 times
with replacement, using seed 261220. The order statistics are 250
and 9,750 of the percentage for each comparison.

```sh
python3 -B history.py | cmp - prior.json
python3 -B test_repeat.py
shasum -a 256 -c engineering.sha256
```

To repeat the engineering check from scratch first reconstruct
[paper 15](../research-splice/reproduce.md) including its private first
responses and feedback messages. Those prompts must match the original
digests for this comparison. From here, with the same shell variables
and a new output file, run the following.

```sh
export HF_HUB_OFFLINE=1
"$py" probe.py "$work" "$work/probe.jsonl"
```

A new run can give different measurements. Keep the logs separate.
The [block implementation](repeat.py) reuses paper 19's prompt cache
and library loop. No weights or benchmark programs are bundled.
