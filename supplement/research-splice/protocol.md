# A line range or a program as a starting point for local search

26 December 2026 UTC. This is a prospective analysis plan in a private
working repository. It has no independent registration. The [initial
plan](design.md) preceded benchmark generation. I have since evaluated 48
RunBugRun training problems. The official test prompts are prepared. The
164 HumanEvalFix problems already have three model responses each. I have
not examined those responses or judged any of them. The previous experiments
on other models in paper 11 are known. No method will be selected using a
test or transfer outcome.

## Pilot and decisions

One model call on each of 48 training problems solved 3 by a literal
inclusive line range, 11 by a quoted replacement, and 15 by a whole
rewrite. With the same range reply, allowing indentation alone solved 5.
Trying alternate ranges within one line of total endpoint displacement
solved 10, tying the full search. This motivates an inexpensive control.
In a further pilot, changing one syntax tree node of a failed full rewrite
and choosing the first candidate to pass the examples produced another
7 solves and 5 false positives. Applying exactly that grammar to the
original code after a failed rewrite produced another 3 solves and 5
false positives. These are development results. The data motivated the
second question below and a new retry control.

## Tests, selection and auditing

- All 412 enrolled Python submissions on 154 RunBugRun v2 test problems.
  See tasks.py and membership.json for all filters and IDs. Hold out
  the 36,946 input/output pairs other than the four displayed pairs per
  submission, counted across starts. Ignore whitespace separating output
  tokens. Require the displayed checks, too. Source, problem ID and
  statement do not cross from the training pilot. The official validation
  set shares problem IDs with test and is unused. The screening harness
  checks that the original runs on the four examples and at least one
  answer is wrong. No published fix is used for selection. A separate
  calibration will measure the fraction of supplied fixes the restricted
  interpreter accepts, with no change of denominator.
- Transfer is all 164 Python HumanEvalFix cases. Require the displayed
  executable checks plus HumanEvalPack and the additional distinct
  EvalPlus NoExtreme checks from paper 11. Six have no executable example,
  so no placement or syntax-tree search there. Statements and docstrings
  in either corpus can include illustrations, and the model may have
  seen public tasks in training. "Withheld" means excluded from the
  executable selection checks and the feedback mechanism. This does
  not imply independent, secret or exhaustive specifications.
- Use the same local model, chat template and maximum of 512 generated
  tokens for each greedy call. Record every answer, even a length stop,
  runtime failure or bad format. Three first replies per task in shuffled
  order. The retry goes to the same model with the original prompt, the
  rejected whole rewrite and deterministic visible feedback, on every
  first rewrite failing the example check. Request it even where a local
  alternative was found. This generates the counterfactual needed to
  count foregone repairs. No feedback from any withheld test.
- Save the text and digest of each selection before audit. Run all
  decisions including retry before any test-set audit. Score selected
  texts in separate sealed processes. Keep the restricted interpreter
  and time limits explicit. Report unavailable answers and timeouts as
  failures. The measured times describe this implementation and machine.

## Paired comparisons

1. Original question. Compare one literal range with the same answer
   after the first example pass in up to 32 distinct alternative parses.
   Preserve every initial example pass. Only move the two endpoints or
   adjust uniform indentation. Compare indentation alone, the first
   parsable alternative when compilation failed, total displacements at
   most one and two, and a cap of four trials. Include direct quoted
   replacement with a unique match and indentation fallback, and direct
   full rewrite. Score direct and assisted range followed on visible
   failure by the independent rewrite. Count the second call.
2. Pilot extension. Compare one full rewrite with the same answer plus
   the first local edit to its tree that passes the examples, used only
   after failure. Limit the grammar of paper 11 to 192 trials on trees
   up to 600 nodes. Stop after three local timeouts. Reparse and check
   the portable spelling. Record every passing variant for a sensitivity
   that requires a unique spelling. The primary answer is always the
   first pass. Run the same grammar on the original code as a control.
   Retain the same successful first responses across strategies. Report
   local-only performance on the originals and the ordering that tries
   this before requesting a rewrite.
3. Do those local attempts improve the use of calls compared with
   actually asking again? Compare a first rewrite followed on visible
   failure by the full feedback retry against inserting the search on
   the rejected rewrite before that same retry. Report the analogous
   source control and a unique-spelling rule. Charge every call the
   policy would request. Report both solves gained and solves displaced,
   including the original retry results for every intervention. These
   are policy replays with real replies, no measured provider savings.

The principal measures are the paired change in joint solves per start
for each of (1) and (2), and the relative reduction in calls per joint
solve for (3). Report the number of first responses rescued, the number
passing visible but failing audit, changes to solves and attempts when
retries are displaced, and the total input and output tokens and local
work. Include failures throughout. Resample problems with all their
submissions intact and the same draws for competing policies. Report
central 95% percentile intervals, 10,000 draws, Python seed 261226,
separately for each corpus. Intervals are descriptive and marginal.
Retain negative and inconclusive results. All other analyses are
exploratory. No claim that passing the examples alone warrants deployment.
