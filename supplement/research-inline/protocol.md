# Can a file service combine reads from the same agent step?

Study 38, 26 December 2026 UTC. Internal protocol following development
on 11 tasks. Earlier papers used these logs, in particular papers 30,
33 and 35. Paper 33 already reports tool and read frequencies. The 40
test tasks are reserved here for the new measurements only.

## Motivation and intervention

On development, only two of 369 Sonnet text reads and none of 30 Opus
text reads had all their nonblank lines as substrings in any single
output of the preceding step, even without address checks. We therefore
changed direction. In pure multi-read text steps we found 232 Sonnet
requests in 60 steps and seven Opus requests in three. The trial counts
differ greatly. A preliminary grouping check after exclusions suggested
a much smaller incremental benefit once a whole-file batch tool and
same-file coalescing were both available.

Multi-file reads already exist. The
[MCP filesystem server](https://github.com/modelcontextprotocol/servers/blob/main/src/filesystem/README.md)
offers a whole-file operation. A range-aware vector request is a single
application method, compatible with transports that do not support
[JSON-RPC batch arrays](https://modelcontextprotocol.io/specification/2025-06-18/changelog).
We study whether allowing a different range on every file adds anything,
including beyond simple single-path grouping. A caller already has the
read arguments from the same turn. It issues one backend request per
packet and retains all individual authorizations, tool results, IDs,
ordering and read-before-edit bookkeeping. This does not remove agent
actions, change model prompts, save model calls or establish that a
particular existing harness makes one remote request per read.

## Eligibility fixed before test extraction

Use only the selected benign Terminal-Bench 4.1.0 jobs and exact task
split of research-frontier. Select class 4 for Sonnet 5.6 and Opus 5.6
in Claude Code 2.1.354. Verify trajectory digests first. Analyze each
model on all its own supported tasks, including failures. Count every
agent tool request and Read, even in ineligible trials. No grades,
messages or reasoning enter the study. Never execute archive contents.
Report only aggregate counts and synthetic measurements.

* Keep pure agent steps of at least two Read calls with unique IDs. Reject
  trials with delegated agents, sidechain markers or invalid or decreasing
  timestamps. Use the study 35 checks. Separately omit any trial with a
  recorded background Bash launch. Never combine across steps.
* Decide on arguments alone. Require a normalized absolute path, optional
  positive integer one-based offset and optional positive integer limit up
  to 2,000 rows. Reject unknown options and paths ending in known image,
  PDF or notebook extensions. Use the whole step or abstain. A real host
  must pin one authorized snapshot, principal and policy, preserve per-call
  audit state and reject interactive or non-independent operations.
* Use consecutive packets of eight calls, including any final singleton.
  Compare independent dispatch, duplicate-argument elimination, a vector
  of whole-file calls with all explicit ranges dispatched separately,
  that control plus same-path grouping for ranges, a generic vector of
  all calls and the same vector with a single content load for each path.
  Each control can deduplicate exact argument repeats in a packet.
  Report packet widths 2, 4 and 16 as sensitivity checks.
* For any combined request, independently restore every ordered item
  from path, requested range, unnumbered text and file length. Check
  line count, starting row, full range up to EOF, same-path overlapping
  rows and file lengths, error status, linked call IDs, exact numbered
  raw tool text, structured metadata and exact ATIF content including
  its metadata appendix. A whole-file batch requires complete files.
  Bound the encoded service response to 4 MiB per packet. If validation
  fails, debit one extra backend request for the unsuccessful group
  plus individual fallback for every affected item. Singletons cost one.
  These checks establish representability given the current source data.
  They do not establish availability of a snapshot or actual dispatches.

## Outcomes

The primary contrast is net backend requests avoided by a range-aware
vector relative to whole-file batching, per 100 recorded Read calls in
Sonnet. Report Opus separately. Show counts over all tool calls, scope
by task and trial, rejected groups, dispatches, extra content loads
avoided within a packet versus generic batching, and the increment beyond
whole-file plus same-path grouping. A backend that already dispatches
the equivalent vectors has zero further request saving. If each distinct
file is already loaded once per step, same-path coalescing saves zero
additional loads. With undocumented storage and dispatch, zero remains
a possible result for the historical systems.

Use 10,000 paired whole-task resamples, original split order, Python
random.Random(261238).choices. Recompute pooled ratios on each draw,
report ordered values 250 and 9750 and suppress an interval if any draw
has no denominator. Include leave-one-task-out range and largest task
share of absolute gains. These checks concern sensitivity to task mix.

## Separate local host experiment

Build an executable reference adapter and compare on authored synthetic
text only. Use a persistent local socket pair service with identical
interval, authorization and rendering logic. Measure direct in-process
calls, serial dispatch, four concurrent independent lanes, a pipelined
single connection, generic vector requests and coalesced vector requests.
Compare whole-file dispatch as well. No external traffic or artificial
network delay. Include independent small files, several ranges of one
file, larger replies and an explicit slow-file case with per-file delay
to expose head-of-line blocking. Randomize order within paired blocks
with a fixed seed, warm up and take at least 40 pairs per condition.
Record backend requests, file loads, transferred bytes, first complete
result and all-results elapsed time. Require identical ordered receipts
and include deliberately failing synthetic cases. Publish all workload
definitions and timing pairs. Treat the host effects as local. Compare
against the strongest observed alternatives, including any regression.
