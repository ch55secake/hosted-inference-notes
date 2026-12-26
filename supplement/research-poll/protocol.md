# Can a terminal wait through an empty return?

26 December 2026. Study 31 concerns a tool interaction in archived GPT-6.3
Astra sessions. The decision to extend a wait would be an explicit option
for a closed, noninteractive job. A run in which the next visible action
is a poll does not authorize us to replace that decision in a live agent.
The main measurement is structural opportunity. We will implement and test
the separate wait primitive on newly authored jobs. No archived action may
be executed. No hidden reasoning, prompt, code or command text is needed.

## Data already seen

Use the same pinned maximum-effort Codex 0.177.1 Terminal-Bench 4.1.0 job
as [paper 30](../research-frontier/protocol.md). It has 55 development
trials on 11 tasks and 200 test trials on 40 tasks. Earlier studies used
general counts, grades, timing and cost on these trials. We know that
the test panel has 9,612 ATIF-reported inferences. On development there
were 1,409 write_stdin actions on 3,509 inferences. Among 173 silent
solo command launches 129 were followed by a single empty poll of the
matching session, 78 of which returned an exit. The sole-session rule
excluded 21 of the 78 before testing any output limit. We have not
scored these sequences on the test panel. This is a held-out analysis
of a reused archive. It cannot serve as an independent model experiment.

For a separate transfer, use the pinned native Codex 0.166.0 sessions
on the [50 Zero2Repo projects](../research-judge/sessions.json) already
selected in [the timing study](../research-transfer/astra.md). The
investigator of study 34 reports 104 writes or polls out of 4,652
native terminal requests. Cases 001, 003 and 005 were inspected for
format. Report them separately and score the other 47 projects, three
attempts each, as the external test. The 50-project index provides
identity and provenance only for this analysis. Prior knowledge of
totals, other studies and format differences makes transfer descriptive.

## A narrowly specified measurement

The primary numerator counts a single immediate terminal poll with an
exited response, following an eligible launch. Count at most one per
launch. The denominator is every ATIF-reported inference in the test
panel, including prose, errors, tools other than the terminal and all
other calls in the same sessions. Report the ratio as opportunities per
100 inferences. A matched visible interaction is not a complete prediction
of the sampled model response, future decisions or elapsed time.

* Require a single exec_command with no TTY, a unique matching tool
  receipt and a direct, anchored running-session header. Its original
  token count must equal zero and the bytes after Output and its newline
  must be empty. An earlier visible launch message is allowed. A caller
  would already have received the message before the extra wait.
* There must be exactly one intervening ATIF system event reporting this
  session as the only running session, and no other user or system event.
  An absent, changed or ambiguous marker fails this rule.
* The very next inference must contain one write_stdin with the same
  integer session ID, chars equal to the empty string, no visible message
  and no other action. The only optional keys are yield_time_ms and
  max_output_tokens. Check types. The output limit, including omission,
  must be unchanged. Wait budgets need not match because the proposed
  operation waits for an event. Report exact same declared yield as a
  stricter sensitivity. Join the unique matching receipt and require an
  exited header. Do not inspect exit status to select successes.
* Each match can move at most one poll out of the model loop conditional
  on permission, a sufficient deadline, stable job behavior, intact
  buffering and no unrecorded interruption. The interface changes the
  transcript. Expose the log in the final response to a caller. Count
  no change in solved tasks, billed tokens, model quality or actual
  provider requests. Do not treat a different next action as a saved call.
* Show a funnel of all write_stdin actions, empty ones, single message-free
  polls, silent launches, eligible launches, aligned actions, continued
  running sessions, exact exit matches, and exits whose displayed poll
  wait is zero. Count coverage over tasks and sessions. Recompute the
  exit share among eligible launches. Show the unrestricted silent-launch
  rule without the sole-session check, holding all other conditions fixed.
  As an independent control, report launches with nonempty initial
  output that otherwise meet the sole-session rule. They are ineligible
  for the proposed extension. Give broad counts of consecutive empty
  polls after a silent launch until visible output, change or exit.

## Time, transfer and uncertainty

Give a conditional ten-second extension analysis. Among direct exit
matches, a pessimistic time proxy from the first call timestamp is the
difference between successive call timestamps plus the second displayed
wall time. Report the subset within ten seconds using that proxy, also
at 1, 5, 30 and 300 seconds. Report missing or decreasing timestamps.
The clock origin and recording lag are unvalidated. Give the deliberately
loose worst extra wait of ten seconds times the number of eligible
launches without a match inside the window. This is exposure if a caller
opts in on every eligible launch, not a prediction or a measured delay.
An interruptible implementation returns by its configured deadline plus
scheduling overhead. A run that simply raises every timeout is outside
the proposed mode.

On native sessions segment recorded inferences at event_msg/token_count
and cross-check token_usage_record events. Require one usage record in
each matched interval. Only compare direct action and receipt links,
with no additional visible message or other action in the poll interval.
Do not assume an ATIF sole-session marker is available. Use the relaxed
rule on both archives for the external comparison. Withhold any rate
whose denominator cannot be established. If native tool events cannot
be aligned, give coverage and stop the transfer. Count finished and
open responses separately. Do not infer one request per tool.

Combine counts within task across attempts and resample paired whole
tasks in the fixed order 10,000 times with Python random.Random(312026)
and choices, retaining one-based order statistics 250 and 9,750. Withhold
a bootstrap interval with any undefined draw. Include leave-one-task-out
ranges. These distributions describe variation within the selected
benchmark. No minimum effect or acceptance threshold is presumed.

## Local mechanism

An opt-in invocation may add a grace period after the ordinary yield
if a foreground job would otherwise return no bytes. Preserve stdout,
stderr, exit code, user cancellation and a hard deadline. Do not send
stdin or reissue the command. A timeout must return control and any
buffered bytes. Compare with ordinary fixed yields and a longer first
yield, including cases where waiting would hide useful work. Use only
authored processes, status receipts and deterministic simulations.
Report observed host interactions and any missed deadlines, output
mismatches and added waiting. These are not new samples from either
hosted model.
