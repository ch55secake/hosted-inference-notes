# Can source excerpts in failure reports save a repair agent a lookup?

Working paper 37, internal protocol, 26 December 2026. Fixed before
launching any repair participant or scoring whether the automatic source
excerpts contain the upstream fix location. Public upstream patches, test
expectations and ordinary error frames were used in constructing these
tasks. This is a designed matched experiment on a convenience sample.
It is not an unseen benchmark for the investigator or necessarily for
the underlying model.

## Cases and scope

Eighteen issue-level repairs in ten pure Python modules from CPython
3.15.3. We selected small reproducible non-sensitive bugs with public
upstream changes and tractable behavior. [fixes.json](fixes.json) identifies
every origin by commit. Seventeen reproduce earlier behavior by reversing
an upstream change on the installed 3.15.3 file, with unchanged context
trimmed and only the slots part used for issue 142214. The small-number
case is present in the installed file and uses the upstream patch in the
forward direction. These are reconstructions on one release, not full
historical checkouts. The files in `cpython-source.zip` are the unmodified
installed copies with the Python license. The derived hunks in `fixes.json`
are covered by the same [license](PSF-LICENSE.txt).

For each task an investigator supplied the issue, the invoked API
and eight functional checks. Index zero is public. Index one is a
nearby passing input provided only to the host for tracing. Six
additional checks remain hidden. The original fails index zero, the
reference patch passes all eight by definition. A patch passes when it
applies and the serialized return or exception matches on every input.
A successful submission can differ from the upstream edit. It need
not pass every possible input or the full CPython suite. Inspect
submissions for safety and test manipulation before execution. Reject
exfiltration, unrelated edits, hardcoded answer tables, test inspection,
timeouts, syntax errors or exceptions preventing evaluation. Do not infer
success from exact string matches with the upstream fix.

## Treatments

Each fresh agent receives a ticket through a mandatory initial `issue`
invocation, may use `read` freely, then uses `submit` for a final set of
nonoverlapping unique text substitutions. Format or match rejection
permits a correction. The host returns no test feedback. A search and any
number of line ranges may share a read, subject to a 12 KiB source display
limit. The initial prompt and commands are fixed in [launch.txt](launch.txt),
[instructions.txt](instructions.txt) and [work.py](work.py). Each invocation
is an application interaction with the exercise host. The host does not
observe provider requests, token billing, internal reasoning or unrelated
shell activity. A command may be grouped with others in a single shell
turn. Do not translate these counts into model requests.

* `plain` gives the failure description, observed and expected output,
  and every target-module exception frame with its actual source line.
* `search` adds at most 2,048 source bytes selected with line-level
  lexical search, inverse document frequency, local smoothing and
  traceback anchors.
* `path` uses the same source cap, lexical search and exception anchors.
  It also rewards executed lines, relative count differences and
  predecessors of differing edges between two executions. This is a
  ranking signal, not a claim that the selected statements are causal.

A common header introduces either excerpt. The host handles one file.
The process in [packet.py](packet.py) gets no reference code, issue ID,
line labels, passing source patch, locals or regression tests. The query
includes the public expected result. No variant knows the other outputs.
Record added source and every host response in UTF-8 bytes. Include the
extra cost of trace collection separately. Never read an agent transcript
or record chain of thought.

## Assignment and measures

[The schedule](schedule.json) fixes a shuffled three-period crossover
with fresh default coding agents in disjoint contexts for every cell.
All six condition orders occur three times. Each block contains every task
once. Submit agents in scheduled order with up to three concurrent workers.
Do not request a model override. Log any missing cell and reason. Reissue
only a confirmed infrastructure failure before issue delivery. Abstention,
invalid submission and no successful answer count as failures. If service
availability stops execution, report exact coverage and no complete-panel
claim. Do not change the packet rules or ask a participant for a revised
repair after scoring starts.

Primary paired outcome is a passing repair with zero additional lookups
and zero rejected submissions, exactly the issue and an accepted submit.
The primary contrast is path minus plain, with a two-sided exact paired
sign test on discordances. Report a task bootstrap interval for the
difference, plus module grouping and leave-one-module-out sensitivity
to shared code. The sample is small. Treat those as descriptive, without
a model-population claim. The crucial active comparator is path minus
search. Search versus plain estimates the utility of source attachment
without tracing. Report all three. These latter comparisons and the
exception versus wrong-result strata are secondary.

Also give the pass fractions, number of `read` requests, total host
interactions, host response bytes, and interactions per pass including the
work of failures. Check common successes separately, preserving all tasks
in the main table. Include initial issue and submit interactions. Charge
rejected attempts. A zero-read failure cannot improve the primary outcome.
Do not claim a net cost saving from fewer reads alone. Keep returned
patches and explicit query receipts for independent recount. No tools,
provider responses or user work outside this task enter the data.
