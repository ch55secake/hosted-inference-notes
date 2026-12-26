# Can tests locate the edit?

## Initial plan, before benchmark generation

25 December 2026 UTC. A sanity example (add two input numbers) has been run.
No model output for the study has been seen. The target is a demonstrable
improvement in *executed repairs per model call*. The specific failure of interest
is a correct replacement attached to an incorrect line range. Try other Python
line intervals at the same revision on a failed visible check, keeping the
model's proposed lines intact except for uniform indentation. Never replace
a visible pass. Report the correction to the agent. Bound the number of executions.

Generate an ordinary full rewrite, a unique search/replacement and a small
line-range patch, with the same examples and task. Use the pinned MLX conversion
of Qwen2.5-Coder 7B Instruct (4-bit), greedy, 512 new tokens, separate calls, shuffled
order per problem. Include all started calls and failures. Compare raw range with
the identical call and a local placement search. Include an indentation-only fix
and nearest alternatives without using test labels as controls. Compare the best
direct format and a retry. Distinguish speed and solve claims. Check failed
repairs that falsely appear to pass as carefully as recovered successes. Report
the search's runtime and calls to the test suite. No feedback from withheld cases.

The primary natural-bug study will use RunBugRun v2 Python and a development split
to decide feasibility, finalize exact filters, policy, controls and cutoffs.
Separate transfer study on **all 164** Python HumanEvalFix cases with the checks
from paper 11, including six without executable examples. No filtering on model
behavior. Keep this transfer sample sealed while decisions are made on development
data. HumanEvalFix and its outcomes on *other* models are already known from paper 11.
If better hypotheses emerge from the pilot, record them distinctly before
examining the remaining results. No claim of independent preregistration.
