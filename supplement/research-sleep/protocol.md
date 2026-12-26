# Recorded timers and the order of repair attempts

Internal plan for study 35, 26 December 2026 UTC. This is a follow-up to
study 30. The job-level timing and success contrasts, release scope and
identity audit were already known. Other studies in this collection have
used these trajectories. We explored leading timer patterns, clock
outputs, concentration and timing contrasts on the 11 development tasks.
The 40 test tasks are reserved here for this new timer measurement. This
is an internal chronology, without independent registration.

## Population and observation boundary

Use the exact Terminal-Bench 4.1.0 tasks, split, job files, grades,
timestamps and identity rules in the sibling research-frontier supplement.
Use only Claude Code 2.1.354 Sonnet 5.6 (S) and Opus 5.6 (O) trials with
the requested header and every named agent step in agreement, including
at least one such step. Check raw bytes against the prior identity hashes.
Include failed trials and all zero observations. Keep trials together
within tasks. Primary analysis covers the 39 test tasks with support for
both models (9 on development). Also report each model's own support.
No extra models, tasks, execution, tool invocations from the archive or
new reader requests. Ignore reasoning entirely. Read only structural
fields required below. Release aggregate statistics and reproducible
source only, without recorded commands, messages, outputs, paths,
identifiers, timestamps or trial records.

## Fixed timing rule

On agent steps, count Bash calls beginning after optional whitespace with
a bare sleep token followed by horizontal whitespace, a positive decimal
number (1 to 7 integer digits and optionally 1 to 6 fractional digits),
optional seconds, minutes or hours suffix (s, m or h), optional horizontal
space, and a semicolon, newline, end, double ampersand or single ampersand.
Use integer microseconds. Count the first duration only. Treat shell
separators as syntax markers, without executing, interpreting or trusting
the suffix. Embedded waits and other blocking operations are out of scope.
For every detected timer report counts and nominal duration by the first
applicable disposition below. Record background, interruption and error
indicators marginally too.

1. Explicit or reported background launch, including a single ampersand,
   request background flag, background ID or output path.
2. Interrupted, timed out (explicit timeout result metadata), error
   result, or declared call timeout shorter than the nominal request,
   in this order. An error alone need not mean the timer failed.
3. Double ampersand or non-unique tool invocation on the step.
4. Missing or ambiguous attached observation, call ID, result or explicit
   clean status. Require a single result linked by the call ID in the
   same step, false error and interrupted flags, string stdout and stderr,
   plus a valid positive numeric timeout in milliseconds if supplied.
5. Whole-session race guard. Reject sessions with sidechain or agent ID
   markers on steps, linked subagent trajectories or explicit delegation
   tools (Agent, Task, delegate or spawn_agent). Separately reject missing,
   naive, invalid or decreasing step timestamps anywhere in the session.
6. Require an immediate next step with agent source and strictly later
   timestamp. Both timestamps must lie in the closed recorded agent
   execution interval. Reject shorter gaps than the nominal duration.

Call the balance compatible. Sum only nominal duration W, never the
full gap. Verify nonoverlap and W no greater than the sum of eligible
gaps, itself no greater than agent execution T, per trial. These are
single-call, foreground, timestamp-compatible waits on the recorded
controller. A compound command can succeed if the timer did not. Unseen
concurrency, timestamp semantics and logging artifacts remain possible.
No claim of verified process completion, CPU idleness or recoverable time.

## Independent diagnostics

Before applying the minimum-duration comparison, report the count and
nominal duration with gap in [d,d+60 seconds], and its placebo expectation
if durations were randomly reassigned within the same trial. Also report
the comparison restricted to trials with multiple distinct durations.
This checks specificity of alignment with the requested d. It does not
randomize the underlying behavior. For calls whose remaining suffix ends
in a simple date inquiry (optionally UTC, optionally under /bin) alone
or after a semicolon or newline, count final nonempty stdout lines in
the standard English UTC/GMT whole-second date form. If the printed second
is D, check whether [D,D+1 second) intersects [step time + d, next step].
Report how many are within two seconds of the expected time as well.
Clock output is untrusted corroboration from a selected subset. Do not
extrapolate it. Repeat the decomposition separately requiring empty
stderr, a gap within 60 seconds of nominal, and absence of any recorded
Bash background indicators in the entire session.

## Paired decomposition and fragility

For each common task compute mean seconds T, compatible nominal seconds W
and pass fraction p within each model's retained trials. The two original
attempts are independent empirical draws on the same task with a perfect
first-grade stop, exactly as in study 30. Write E for an equal-task mean.
Report mean T for S then O and O then S and their difference

    G = E[p_O T_S - p_S T_O].
    H = E[p_O W_S - p_S W_O].
    R = G - H.

The primary endpoint is H in seconds per task. Check it and G against
explicit product enumeration. Report H's sign and size even if near zero.
Give each term separately and H/G only when G is nonzero, allowing negative
values or values over 100 percent. Report W/T as a ratio of equal-task
means by model, distinct from pooled trial sums. Include all-compatible
timer counts, total duration and the fraction of all detected nominal time
that is compatible. No model ranking rule is selected from these results.

Report paired whole-task bootstrap ranges for G, H, R and the difference
of the two W/T shares using 10,000 random.Random(261235).choices resamples
in split order. Use ordered draws 250 and 9750, suppressing intervals
with any undefined draw. These are composition sensitivities, without an
independence assumption about attempts or products. Give the range of
deleting each single task, signs by task and concentration of W_S + W_O
and absolute task H on the top one and two tasks. Also delete the top
one and two by absolute H, breaking ties by original split order. As a
pairing check, restrict to ranks 0 through 4 shared by both models within
a task (original trial-ID digest ranks), report support, redo the product
on these ranks and compare only equal-rank pairs. These ranks are arbitrary.

## Boundaries of an intervention

The case of entirely indispensable waits leaves G unchanged. With paths
and grades fixed, subtracting every compatible second from both systems
gives R. Allowing any portion of compatible time in each trial to disappear
independently gives the accounting envelope from G - E[p_O W_S] to
G + E[p_S W_O]. Neither calculation estimates actual time saved.
Discuss observationally indistinguishable early and last-moment readiness.
An operational wake-up mechanism would require an owned unit of work, a
validated durable completion predicate, race-free subscribe and recheck,
and deadline and cancellation behavior. A changing log or an unchanged
reply does not identify a safe wake-up. No deployment or causal test is
claimed.
