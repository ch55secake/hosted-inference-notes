# Paper 25 transfer. From a coding agent to its tool runner

26 December 2026 UTC. Prospective local plan for a secondary test.
Paper 25 separately studies model prompt deltas and assistant replies.
Its pilot on 35 other episodes suggested roughly 5% lower wire size
using a common Zstandard history. This test studies a different boundary.
We measure only the agent's remote tool requests and corresponding tool
observations. No network, model, sandbox, replay of code or timing test.

## Population

Use the first training shards in the qwen38_flash_next thinking-medium
SWE-rebench-v2 directories, one each for OpenHands and SWE-agent, from Open-SWE-Traces
revision `b2a38bbb486d2b42d0867bca0b217ae00e058799`. Verify the two file
digests fixed in [paper 14](../research-toolrounds/inputs.py). The first
120 episodes per harness were previously inspected for tool formatting.
For this endpoint we inspected only that slice and the metadata needed
to form groups and count overlap. Previous studies used these archives
for unrelated endpoints. No compressed sizes from them informed this plan.

The two cohorts each contain 2,500 distinct issues. Remove from both
primary populations every lowercase repository represented in either
120-row pilot slice. This gives 1,744 OpenHands episodes in 967 repository
groups and 1,765 SWE-agent episodes in 964. There are 187 shared
(repository, issue) pairs in 165 groups. Analyze each harness separately.
Also report full-shard totals, the matched subset and the subset of
primary episodes where no shell or editor call is dropped. These are
sensitivity checks. No selection on outcome, patch, message size,
compression result or episode length.

## Pair and serialize

* The archives lack tool receipt IDs and receipt names. Require an assistant
  message containing one structured function call and exactly one immediately
  following tool response. Exclude all multi-call batches, ambiguous
  receipts and unpaired calls. Do not infer a pairing from content.
* Require a nonempty request ID, type function, string arguments encoding
  a JSON object and a nonempty string observation. Keep execute_bash for
  OpenHands, bash for SWE-agent and str_replace_editor for both. Skip
  thought, control, finish and submission actions. Count calls,
  observations and exclusions. Keep errors. Order retained pairs as in
  the original episode. Record episodes with no pair at zero traffic.
* Encode the actual function name, one LF, and the original arguments
  string as one UTF-8 request. Use the unmodified tool content string as
  one UTF-8 response, preserving harness wrappers, errors and whitespace.
  Do not reformat arguments. Omit IDs on the wire because there is only
  one pending request in this reconstruction. Never send assistant prose,
  reasoning, system or user messages, tool schemas, metadata, patches or
  outcome fields. These are constructed application records. The archived
  deployment's actual protocol and physical link usage are unknown.

## Transport and checks

Use the unchanged [paper 25 transport](../research-duplex/duplex.py),
SHA-256 `2d4f49d3d8e82d650209b11e5f1ac5ffb7670b486f358f755a140b3560f2d865`.
Run every available pair of an episode in a single ordered exchange
with no response subdivision. Reset every state between episodes,
policies, codecs and cohorts. Charge four framing bytes per record
and both one-byte closing markers as framed records, including all codec
trailers. Count raw, split and joint Zstandard level 3, and split and
joint zlib DEFLATE level 6. Require byte identity at each receive and
exact encoder agreement for joint replay. Check a separate extraction
and test prefix invariance to changes in later records. Never pass any
future bytes to the current encoder, preload a dictionary from the archive
or share state between episodes. Raw current-pair contents travel through
a local pipe only. Distribute anonymous integer ledgers.

For diagnosis, attribute each charged nonfinal packet by direction and
the current call type, distinguishing shell, editor replacement and
all other editor actions. Keep terminal charges separate. These are
charges within the same stream. Earlier actions can influence subsequent
charges. Also report the comparison excluding closing packets.

## Decision

For each harness on the repository holdout, use the pooled reduction
`1 - sum(joint bytes)/sum(split bytes)` as the primary endpoint, with
Zstandard level 3. Require a positive lower 2.5th repository-resampling
percentile in both harnesses and no failed reconstruction before claiming
that the direction transfers. Report how each estimate compares with
the approximate 5% model-traffic pilot. DEFLATE is a secondary comparison,
regardless of its outcome. Also report counts of wins, ties and losses
by whole episode, median episode-level reductions when defined, and
uncompressed bytes. Do not combine the two harness populations.

Use 10,000 paired draws of the full number of lowercase repository groups
with replacement, drawing counts and both policies together in digest
order. Use Python random.Random(261225) separately per harness, randrange
for each sampled group and sorted ratios at one-based positions 250 and
9,750. Report intervals separately from the deterministic fixed-sample
counts. A replayed reduction alone does not establish lower bills,
wall-clock time, deployment safety, compute savings or model improvement.
