# Run inference on a separate machine without sending the evaluator

26 December 2026 UTC. This implementation amendment follows
[the live gate design](../research-gate/protocol.md) and
[the retry plan](../research-retry/live.md). We have neither run the
local search on any of the 384 new problems nor obtained any reply
on them. A change of hardware prompted this record. The fixed
models, sampling, input messages, eligibility, search limits and
analysis criteria stand. The CUDA device may produce different
answers and timings than the original Apple silicon plan.

## Decision order

The original loop considered one problem and, if needed, sent its
request before moving on. The distributed implementation computes
all 384 initial decisions in the same order before sending the first
request. The initial decision uses only the supplied program and its
four examples. No earlier model reply can affect another problem's
routing. Each decision for which the original controller would issue
a request pauses at its pre-call callback. We save all the confirmed
answers as well. This fixes the actual request set in advance.
It may change timeout behavior because search load is different.

The host keeps the restricted macOS workers, all code execution and
the reserved database. It uses the pinned tokenizer on the CPU to
fingerprint each outgoing request. Only the chosen messages, numeric
key, rendering fingerprint and measured feedback time enter a
generation packet. On the separate machine the model verifies the
rendering and processes each message in order, one at a time with
a fresh cache. The generator uses the original greedy loop and never
executes a generated program. Check the entire local model snapshot
on each launch and repeat the two artificial warm-ups per stage.
Actual request timestamps and the stage clock come from this same
machine. Both machines use elapsed intervals for individual costs.
We never subtract wall-clock readings from different hosts.

Close a stage by verifying its input, number of calls, log digest,
order and reply fingerprints, then doing the visible checks on the
host. The next stage cannot be prepared without those receipts.
After the initial pass spend the fixed number of saved requests on
the first visible failures. After closing this second pass obtain
the skipped first replies for comparison. Repeat for the second
model with the same local choices. Verify and seal the public
decisions of both models before any reserved grading. Keep grading
local throughout.

The sum of serial times charges every reached component under its
measured duration. It excludes setup, host transfers, journaling,
queueing, warm-ups and final grading. It is a reconstructed serial
charge. The study makes no claim about the elapsed time of an
interactive deployment across the network. Every actual call in
the comparison is counted, including each shadow reply.

## Verification

The [host adapter](route_phase.py) calls the original
[decision procedure](../research-gate/online.py). It saves the
request set and can resume after a completed visible test.
The [VM process](generate_phase.py) verifies the request digest
and snapshot, saves raw responses and creates a receipt. The
original [commitment checker](../research-gate/commitments.py)
and [cost reconstruction](../research-gate/estimate.py) operate on
the combined logs without modification.

Run here with Python 3.11 or newer.

```sh
python3 -B -m unittest test_route_phase test_phases
shasum -a 256 -c phases.sha256
```

The [synthetic exercise](test_phases.py) uses both adapters with the
same mock reader and worker as paper 18. It interrupts visible checking
after receiving an answer, resumes without issuing it twice, runs all
three stages for both readers and checks the final request order,
solves, false acceptances and rejection of a changed raw log. No real
model or submitted program is used in this test.
