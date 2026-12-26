# Implementation checks before the first model call

The [decision rule](router.py), [protocol](protocol.md) and
[membership](membership.json) were recorded at
`8eeae952a2bbf78660f13eafb085fa96ff7697dd`. A code review before any
model generation or local search on these problems prompted three
implementation changes. All selection and accounting rules are unchanged.

- Preserve the search and confirmation before issuing a request. An
  interruption between receiving and grading a reply can then be resumed
  without rerunning a timed search, changing the choice or losing the call.
  Reject a journal with missing or out-of-order events.
- Verify every file of the chosen [weight and tokenizer snapshot](../research-address/checkpoint.py)
  and bind its manifest to the startup record. Check the same files again
  before a resumed run.
- Repeat just the reserved audit with twice its timeout, as the protocol
  requires. The original draft reused the extra visible retest from
  paper 15, which could have changed eligibility for the longer audit.

Each stage hashes the raw journal and all decisions as it closes. The
first stage also hashes the saved request choices. A separate commitment
over the public, text-free records covers the two models before grading.
Raw programs and outputs stay outside the repository.

The [synthetic run](test_flow.py) interrupts the first pass between
recording a reply and checking it, then resumes with both models mocked.
It checks the route log, actual call order, candidate digests, budget,
shadow calls, public records, gains, losses and false acceptances. The
[commitment builder](commitments.py) validates matching confirmations,
timeouts and displaced responses directly before producing the public
records. The independent [counter](estimate.py) checks numeric routing
again as it prices the decisions.
