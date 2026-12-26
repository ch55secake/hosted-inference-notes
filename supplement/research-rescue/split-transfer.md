# Follow-up transfer to Split

26 December 2026, 00:00 UTC. This follow-up was designed **after** analysing
Single, before downloading the Split trajectories. The upstream model means
are known. The [task card](https://huggingface.co/datasets/JetBrains-Research/SWE-TaskFlow-SWE-Bench-Pro/blob/5d13d3f8b2bb6d44e123c4ba4962104d7d10de66/README.md)
gives Split exactly three ordered issue prompts and one grade on the
cumulative patch. The [agent archive](https://huggingface.co/datasets/JetBrains-Research/SWE-TaskFlow-SWE-Bench-Pro-Trajectories/tree/a5ec6ad8428715a689ee62cf7cef82334773c958/data/split_prompt)
provides separate repeated runs.

Apply the frozen Single preview and preflight rules, without retuning, to
all three Terra repetitions on the same 559 held-out issues. The other
models and the QA condition are outside this transfer check. Verify issue
identity against Single. Use only the original 140 development issues to
adapt the extractor. Reserve the issue set aside for Single, rank 378.
Freeze the scoring code again before opening the held-out Split messages.
Include all 1,677 scheduled jobs in totals and stop at no intermediate
result. This is a change of protocol on familiar tasks.

The harness knows there are three scheduled issue prompts. Activate
the guard only on delivery of the third, and only if the same submission
contract is present. Preserve both preceding submissions and all earlier
model decisions. Compare each final incremental patch to the archived
third submission, holding the previous two patches fixed. Require evidence
that the cumulative patch used for scoring matches the archive. An
unverifiable identity earns no saving and costs any possible pass, as in
Single. Charge all three prompts' model calls, including no-tool responses
and failed attempts. Report possible loss of ordinary text and distinguish
untruncated tool output from what the model could have seen.

Report both rules as follow-up estimates using the original conservative
bound and 10,000 paired issue resamples. Keep the original 2% and 5%
thresholds for material gains and 0.5 and 2 percentage-point loss limits,
respectively. Also indicate whether intervals lie above zero. Do not pool
the two conditions or generalise to changing the first or second turn.
