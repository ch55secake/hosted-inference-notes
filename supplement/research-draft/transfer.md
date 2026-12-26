# Transfer to other trajectory archives

26 December 2026 UTC. A secondary comparison after the main archive
results. It tests action arguments, separately measuring extra prose and
reasoning fields. These archives do not provide the original model’s
generated token stream. No action, command, downloaded code or template
is executed. No inference or latency saving is assigned to these records.

Reuse [paper 14’s external populations](../research-toolrounds/README.md).
For SWE-smith choose the same 10,356 issue IDs from shards 1–7 after
excluding shard 0, where we inspected script creation and follow-up
formats. Break trajectory ID ties by file and row number. On shard 0
of both OpenHands and SWE-agent in Open-SWE-Traces, use all 2,500 issues
each. A sample of the first 120 runs in each informed the receipt parser.
Their execution roles carry no usable tool IDs, so require immediate
adjacency and the literal acknowledgment with path. Treat these two
cohorts as exploratory. Paper 14 already reported reasoning fields on
different transitions in them.

Require one structured create call with path, command and nonempty
file text. Parse the SWE-smith XML dialect only when there is one
well-formed tool block after any prose. Accept a plain absolute path
of one or more directories and a Python filename, with the restricted
ASCII component rules of [the first comparison](archive.md). Remove only
the expected observation wrapper, normalize CRLF and strip outer whitespace
for the receipt. A following assistant turn must exist. The predicted
action is the harness's single shell tool with only one parameter, the
same change into the script directory and invocation of python by basename.

Count exact argument matches, how many of those include any assistant
prose, how many have any nonempty reasoning, and how many have neither.
Also count direct calls using the absolute filename without a change of
directory, and invocations by basename without one. Give all assistant
turns as a denominator too. Do not inspect or store reasoning contents.
No feedback, outcome or patch field enters selection.
