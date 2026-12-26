# Read requests at the edge of a file

Frozen analysis plan, 25 December 2026 UTC. This is a local, prospective
holdout plan. It is not a third-party preregistration.

## Main experiment

Use Nebius SWE-rebench OpenHands trajectories at revision
`35455389ab51bf5e2306bfd436ef72d0f98bf882`. Select exactly one run per
`(repo,instance_id)`, minimizing the hexadecimal SHA-256 of the UTF-8
trajectory ID. Develop on repositories whose lowercase UTF-8 name hashes
to a first hexadecimal digit in 0, 1, 2. Evaluate the other repositories
once the rules below are fixed. This selects 1,605 development issues in
350 repositories and 4,701 held-out issues in 1,473 repositories. No
filter on outcome, length or issue. The full archive's dimensions, split
sizes and tools metadata have been checked. Only development messages
have been examined so far.

The development search started with line-number formatting and encountered
668 requests for a valid first line and a last line past EOF. In 603 cases
the next request was for the same interval through EOF. Of those 603, 143
were whole-file requests. Historical whole-file formatting can add a
spurious final empty row. Preserve the distinction between the requested
source interval and the exact displayed bytes.

For an authorized, stable, ordinary text-file snapshot only, let N be the
file's line count (a terminating newline does not add a line). For a
two-integer inclusive request with 1 ≤ start ≤ N < end, read start
through N, disclose EOF and preserve the editor's numbered layout. Use
the regular read mechanism in the same snapshot. Never extend the lower
bound, act on a path obtained from stdout, or repair an out-of-range
start. If the complete replacement feedback exceeds a cap, retain the
usual validation error. Other operations retain their behavior.

* Primary cap is 1,024 Qwen3-Coder tokens including the tool response
  wrappers. Also report 128, 256, 512, 2,048 and 4,096, plus the
  uncapped interval prediction. A blind clamp is an existing control.
* Record every eligible rejection and every assistant call. Credit one
  potential contraction only for an adjacent retry, the sole call in its
  assistant turn with no non-whitespace prose, matching tool and path,
  explicitly asking for the same start and N or -1, or requesting the
  entire file when start = 1. Check the associated tool response is
  successful, complete, has the expected line sequence, and fits the
  cap with the EOF note. Ignore only the phantom whole-file final row
  for interval equivalence. Report stricter payload agreement separately.
  Include all other cases, charges and failures in the denominators.
* Report the fraction of eligible rejections with a credited retry, the
  fraction of *all* assistant steps, and affected issues. A useful narrow
  result requires at least 75% of rejections and 15% of issues, plus
  positive aggregate modeled savings under the conservative cost test.
  Use 10,000 paired repository resamples, seed 251226, with replacement.
  A file-length message before a first request has unknown behavioral
  effects. Break out invalid starts as a negative control.
* Reconstruct hypothetical Qwen calls with the pinned tokenizer, tools
  and chat format. Include prompts, observations, tool arguments and
  assistant text. Compare the frozen transcript to contracting only
  credited retries, retaining the source payload and charging the EOF
  note. For every other eligible error, conservatively allow the larger
  of the original message and a cap-sized replacement, with **no** other
  change. Known over-budget exact requests can be charged as abstentions.
  Compare fully cold input and warm, immediately prior input prefix reuse.
  The primary illustrative prices are 1 unit per fresh token, 0.1 for a
  reused input token and 4 for an output token. These are scenarios.
  Record input and output separately. Test retries containing prose
  separately, and do not assume downstream behavior, bills, latency or
  task success are unchanged.

## External and current-tool checks

On SWE-smith's separate SWE-agent training transcript archive
(`08e109b4a59eaeebf80e4675cd125d42e7ac99a4`), use shards 1–7 excluding
instance IDs seen in shard 0 (used for schema development). Make one
selection per remaining ID by minimum SHA-256 of trajectory ID. Count
the same adjacency and interval match, reporting prose separately.
Use SWE-agent's historical newline convention. Do not use its patch
or outcome fields. Additional recent-harness inspections are exploratory.

The current OpenHands SDK source (`72acd635ccd02dbec55b1f03aedc106754f13646`)
already clamps an end past EOF. It also clips long text in the middle
*before* numbering. Test that different operation separately. For the
first historically clipped whole-file view per selected issue, match the
requested path to a UTF-8 file at the base commit in the public SWE-rebench
task archive. Require the entire visible historical prefix to match the
old display. Include failures and report the recovery rate. On development,
38 of 40 attempted paths matched. Use the matched **base** file, without
claiming the invisible suffix remained unmodified in the run.

Reimplement the SDK's 16,000-character formatting rule independently,
compare retaining complete prefix and suffix rows with their actual
line numbers, and count wrong labels, correct line lookup and footprint.
Test a correction with compact decimal gutters under the original final
character and Qwen token caps. Include a prefix-only control. Check
case-by-case against the source, including exact repeated rows, so that
wrong addresses and wrong returned strings are distinct. Check coverage
of subsequent same-file ranged reads whose contents agree with that
base file. These are evidence and addressing tests, independent of
whether a model would use the address. Secondary data, tests and
sensitivities must be distinguished from the main endpoint.
