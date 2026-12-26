# Avoiding a utility launch when the command already contains the file

Internal plan, 26 December 2026. This retrospective study concerns the
Terminal-Bench 4.1 ATIF archive in the parent study. Design used 11 development
tasks in research-frontier/dev.txt. All 40 tasks in research-frontier/test.txt
remain reserved for this analysis. Other investigators may have inspected
identifiers, metadata or aggregate results. The models and thresholds were
chosen with development and prior research in view. A previous exploratory
replay of SWE-TaskFlow development attempts motivated the exact-reply
control. Do not pool archives or infer that either is an independent
prospective replication. No agent command, program or task data is
executed. No external inference or grades are used.

## Population

Use five scheduled attempts of each task for each directory label in
claude-opus-5-6, claude-sonnet-5-6 and gpt-6.3-astra. Sort by trial UUID
within task and directory as a hypothetical serial retry order, unrelated
to original wall time. Keep all tool invocations regardless of outcome.
For the primary counts require the ATIF agent header and every named
agent step to identify the target, with at least one named agent step.
Display missing and excluded trial counts. As a sensitivity add explicitly
target-labelled agent steps from other trials, leaving all other steps out.
Never inspect reasoning fields or reward data. Never share observations
between models or tasks.

## Intervention

The grammar in literal.py recognises a leading cat with a single quoted
here-document and a simple overwrite or append redirect to a file. Exclude
background or interactive calls. Admit UTF-8 bodies up to 64 KiB, with both
original and rewritten commands at most 96 KiB. Refuse unquoted delimiters,
other redirects and dynamic path syntax. Translate only the first write to
Bash builtin printf, consume a final suppressed argument to preserve the
previous argument, preserve line count, and retain the continuation verbatim.
The primary counts exclude any preceding cd. Show a separate extension
allowing one literal cd separated by a semicolon or &&. The latter is
conditional on reaching the write. Also report the narrower subset excluding
calls with missing results or explicit error flags. A later failure does not
necessarily mean the write failed.

The mechanism requires a normal noninteractive Bash with external cat,
builtin printf, conventional command resolution and no hooks, tracing or
history expansion. Require an ordinary, isolated writable file, successful
redirection and writes, and no dependency on implementation, source text,
subprocess details, timings or other ambient state. A real host would need
to enforce these conditions and leave the logged tool request unchanged.
The archive cannot verify them. Count one potential external cat invocation
avoided per matched tool, never claim a saved agent turn, shell, model
request, fixed output transcript, speedup on a task or a change in grade.

## Controls and estimates

Single-model primary comparison is Sonnet 5.6 because development suggested
the largest direct coverage. Opus 5.6 and Astra are transfer checks. Report
per-model counts and shares over all tools, shell calls and trials. Compare
the direct rule with optimistic caches saving one launch on any repeated
eligible full command or any repeated eligible literal body, even when
destinations or continuations differ. Credit all repetitions after the
first without an expiry or capacity limit. These hypothetical caches would
still have to implement the intended file write. The primary statistic is
100 times extra direct launches avoided beyond the body cache divided by
all tool invocations, including all cold trials and other tools. Report both
direct and extended measurements, total bytes in eligible literals and
the change in command length. Use 10,000 task bootstrap samples, fixed
random.Random(261239).choices and sorted values 250 and 9,750 for paired
95% percentile intervals. Use the same task draws across models. Omit an
interval if any denominator is empty. Estimates are descriptive and
assume comparable independent tasks.

Independently audit exact memoization of Claude Read requests. Save only
complete successful text observations, keyed by all arguments. Test the
most recent earlier step of the same trial, the last observation in a
completed earlier trial, and agreement of at least two earlier trials
without any conflicting stored trial-final value. No predictions between
sibling calls. Compare the entire returned content and structured text
file result, including status. A missing or changed result is an error.
Even one error makes an unguarded policy unsuitable as exact replay.
Astra lacks this specific interface. Never use an apparent read hit to
discount the write intervention or vice versa.

## Synthetic evidence

Test authored fixtures only. Instrument an external cat wrapper and compare
file bytes, mode, stdout, stderr, status and selected continuation state
with the builtin on both locally installed Bash versions. Cases include
apostrophes, multiline UTF-8, literal metacharacters, append, clobber and
a maximum size body. Differential fixtures passed before this plan.
Separately time 40 paired fresh-shell trials for each of 128, 1024, 8192,
32768 and 65536 synthetic bytes, balanced random order with seed 261240,
using the current installed Bash 5 and ordinary unwrapped cat. Include
successful rewriting in the intervention time. Verify file contents outside
timing. Report paired median and deciles, with all raw measurements. Do
not extrapolate timings to benchmark hosts.
