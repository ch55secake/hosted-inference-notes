# Hosted Inference Notes

**Latest research · 26 December 2026 · Frontier coding agents · 15 papers · 113 pages**

[Read papers 30–44](pdf/frontier-coding-agents.pdf) · [Download the offline research bundle](downloads/frontier-coding-agents.zip) · [Reproduce the findings](FRONTIER.md)

On 72 fresh repairs, [adding source locations](preprints/43-location-transfer.pdf)
reduced host interactions per passing edit by **14.4%** with 3.25%
more reply bytes. The [standalone Python script](supplement/research-packages/hint.py)
needs one known file and an issue description. The [usage guide](supplement/research-packages/README.md)
includes the exact tradeoff and a second test suite.

For Claude Code, the [built-in Concise style](preprints/44-batching-instructions.pdf)
kept the full tool menu and used **22.0% fewer tool requests** on eight
Django issues repeated five times under Sonnet 5.6. Both settings
passed the same 35 of 40 attempts. The test results varied little,
so transfer to harder work remains uncertain. The [local counter](supplement/research-instructions/README.md)
reads existing CLI events without sending data to a provider.

**Boxing Day edition · 26 December 2026 · 16 working papers**

[Read the collection (PDF)](pdf/hosted-inference-notes.pdf) · [Experiments and data](supplement/README.md) · [LaTeX sources](src/)

When does the next request buy a better result? These studies follow the
question from the first cache write to a patch that passes its tests.
They use hosted and local language models, public experimental records
and controlled examples. Each paper includes its own methods and references.

**For offline reading**, download the collected PDF above. Its bookmarks
and internal links work offline. The [earlier ZIP](https://github.com/ch55secake/hosted-inference-notes/releases/download/latex-2026/boxing-day-2026.zip)
contains papers 01–07. The [full repository archive](https://github.com/ch55secake/hosted-inference-notes/archive/refs/heads/main.zip)
includes this edition with its sources and measurements. The build below
creates a PDF-only ZIP.

## Frontier coding research · 26 December

**Papers 30–44** · [Collected PDF](pdf/frontier-coding-agents.pdf) · [Offline ZIP](downloads/frontier-coding-agents.zip) · [Source and verification guide](FRONTIER.md)

These fifteen studies draw on **5,038 archived observations** from
3,313 Claude-labelled sessions and 1,725 GPT-6.3 Astra sessions.
The [coverage audit](FRONTIER.md#evidence-and-overlap) counts each
record once across studies, including 1,513 Claude Code sessions labelled
Sonnet or Opus 5.6 from 24–26 December. Three live experiments assigned
210 fresh repair sessions on 52 issues to different reports. The host
could not independently verify the serving model.

For direct use, try the [retry-order audit](supplement/research-frontier/README.md),
the [Claude Code meter](supplement/research-usage/README.md) or the
[Python failure-report adapter](supplement/research-slices/README.md).
The papers distinguish estimated cost, reported inferences, agent tools
and file-service work.

[30 · How much can retry order save in coding agents?](preprints/30-verified-retries.pdf)
With a reliable check and two clean attempts, trying Sonnet before Opus
cut estimated spend per pass from $13.83 to $9.60 on 40 Terminal-Bench
tasks. Both orders pass 84.4% by construction. The cheaper order took
25.9% more serial agent time. Requiring consistent 5.6 labels throughout
left 39 tasks and a 25.7% saving. See the [765-trial audit](supplement/research-claude-bench/README.md).

In a separate replay, Astra before Sonnet used 57.26 recorded inferences
per task against 76.64 in reverse at the same 85% pass rate. The logs
cannot verify the number of requests received by a provider.

The [50-project transfer](supplement/research-transfer/README.md)
found a 0.52% standardized cost saving on Claude 5.5. Pairs with
two failures consumed 96.8% of the reference spend. Even an order chosen
with perfect hindsight could save at most 1.31% across all empirical
pairings. Two Astra tries were faster and passed more often than either
mixed Astra and Sonnet order. The [offline audit](supplement/research-frontier/README.md)
computes these bounds on a team's own trial records.

[31 · Does a running command need another model call?](preprints/31-waiting.pdf)
In 2,061 of 9,612 Astra turns, all visible actions were empty-input
polls. Only 73 matched a narrow rule for collecting a process exit
after a silent launch. An [optional wait extension](supplement/research-poll/README.md)
cut host responses from 144 to 96 on controlled schedules. It saved
none on nine ordinary verification commands.

[32 · Can specification length guide reasoning effort?](preprints/32-reasoning-effort.pdf)
On 110 held-out TestSuiteBench applications, selecting low or medium
effort by specification length saved 7.9% against constant medium for
Astra at similar average test scores. Its edge over an equally costly
random mixture was inconclusive and changed sign with Opus 5.5.
[The cost audit](supplement/research-claude-sources/README.md)
shows why the last local usage record understated aggregate Opus
costs by 36.4% across 990 runs.

[33 · Eliminating a utility launch from literal file writes](preprints/33-literal-writes.pdf)
A restricted shell rewrite matched 1,149 Sonnet and 2,037 Opus
commands in consistently labelled 5.6 sessions. The
[tool replay and timing study](supplement/research-parallel/README.md)
found small local savings under explicit shell assumptions. Reusing
a file view across attempts could return stale text even after two
earlier attempts agreed.

[34 · Can shell exit codes tell a coding agent when to retry?](preprints/34-retry-signals.pdf)
A nonzero status among the last three completed shell results gained
zero successes in 300 ordered Astra pairs on Zero2Repo and one in 800
on Terminal-Bench. [Time per success](supplement/research-judge/README.md)
rose by 11% and 10%, respectively.

[35 · Explicit waits and the time cost of retry order](preprints/35-explicit-waits.pdf)
On the 39 tasks with consistent Claude labels, explicit waits account
for about 385 of 1,223 extra seconds per task with Sonnet first under
the timing assumptions. Even [granting every detected wait](supplement/research-sleep/README.md)
to Sonnet and choosing the most favorable trial pairing leaves a
558-second gap. The logs cannot identify which waits were safe to skip.

[36 · Recovering Claude Code cost estimates](preprints/36-cache-accounting.pdf)
With complete request records and session counters, separating one-hour
writes from five-minute writes reproduced all 108 eligible Opus 5.5
client estimates. Charging all writes at the short rate missed $91.85
of $1,810.62. A stronger local-result method missed just $0.021.
The [offline meter](supplement/research-usage/README.md) checks agreement
by default. It accepted 106 intact logs, all exact, and refused all
108 targeted deletions. The reference is a client estimate. We have
no invoices.

[37 · Can better failure reports save a repair agent a source lookup?](preprints/37-failing-paths.pdf)
In 54 fresh repair sessions, adding a small source view informed by
test execution reduced lookups from 33 to 26 and all host interactions
from 69 to 62. The reports returned 5.15% more bytes. Both arms solved
17 of 18 tasks. With 394 extra checks both solved 16, on different tasks.
Only two path reports avoided a lookup entirely. The primary test was
inconclusive. The [unittest adapter](supplement/research-slices/README.md)
prints the view locally.

[38 · Batching file reads from coding agents](preprints/38-batched-reads.pdf)
A service accepting batches of file ranges could save 106 requests
beyond batching whole files, out of 1,952 Sonnet reads. Grouping ranges
by path accounts for 86 of those 106 requests and all eight on Opus.
The [service example](supplement/research-inline/README.md) preserves
every agent action. Actual dispatch inside the original host is unknown.

[39 · When should a coding agent switch configurations on a retry?](preprints/39-switch-or-repeat.pdf)
From [758 matched Claude Code sessions](supplement/research-expansion/README.md)
in the [24–26 December HalfToken release](https://huggingface.co/datasets/mertdurukan/halftoken-runs/tree/bb24d8824d322d53b4e2de9e6297bc777a02b251),
switching and repeating Sonnet 5.6 setups tied on the primary comparison.
If a switch follows a failed check, starting with the leaner setup
used 1,091 tool requests against 1,234 in reverse for 112 passes in
150 comparisons. A stock-only policy came within 0.52 percentage points
at the same average tool budget. On a separate one-attempt panel the lean
setup used 388 requests versus 493 for stock at the same 54/75 passes.
The panels share issues. The grade records cannot establish independent
test execution.

[40 · Can two reruns guide a coding agent configuration change?](preprints/40-two-reruns.pdf)
A two-round pilot picked the concise setup on six of eight Django tasks.
It saved 13.1% in the reserved rounds. Using concise on every task saved
15.4% with the same 21 of 24 full passes. In the [repeatability check](supplement/research-early/README.md),
substituting an identical baseline run could flip two decisions.

[41 · Can a list of source locations replace a search?](preprints/41-source-locations.pdf)
In 84 new sessions, every edit fixed the reported example. Further checks
found 19 incomplete repairs. On 16 new issues, adding up to 384 bytes of
locations ranked partly by execution reduced reads from 36 to 29 and
host operations from 68 to 61. Both arms passed the same 11 issues,
with 4.1% fewer bytes returned using locations. A [static list](supplement/research-map/README.md)
used 63 operations for 12 passes. On the 18 repeat issues, one lost pass
outweighed three saved reads. The whole-file interval for the primary
change extends to zero.

[42 · Which Claude Code settings change tool use?](preprints/42-claude-settings.pdf)
In 649 Sonnet 5.6 sessions, disabling bundled skills increased requests
from 194 to 212 on 52 matched attempts, with the same 45 accepted.
The client estimate fell 8.2%. A separate Concise comparison saved
144 requests, 116 on pairs where both failed. In an unsharded run the
more restrictive Max configuration used 90 tool requests versus 138
for stock on Django, passing the same 22 of 26 issues. It lost two
passes on SymPy. The [settings and offline comparison tool](supplement/research-components/README.md)
include a check of how alternate pairings change the result on
joint successes.

[43 · Do short source lists help on new packages?](preprints/43-location-transfer.pdf)
On 18 issues in Click, more-itertools and packaging, the static
list reduced reads from 92 to 78 and total operations from 165 to
150. The number of passing repairs rose from 32 to 34 of 36. The
[balanced experiment](supplement/research-packages/README.md) found
a 14.44% drop in operations per pass (exact two-sided p = 0.00325).
The two extra passes came from one issue. The test of total operations
alone was inconclusive. Reply bytes rose 3.25%. With 432 additional
checks both groups lost two passes and the reduction was 14.77%.

[44 · Do instructions to batch work reduce coding agent interactions?](preprints/44-batching-instructions.pdf)
The [448-session Claude Code study](supplement/research-instructions/README.md)
found that explicit instructions to group work used 102 tool requests
versus 155 for Concise with the same restricted menu, but lost one pass.
With the full menu, Concise recorded 230 requests versus 295 for stock
on Django. Bash requests rose from 214 to 216. Dedicated Read, Grep and
Edit requests fell from 81 to 14. On three small projects, requests fell
from 125 to 113 with all 30 passes retained. Only one of the eleven
tasks changed grade anywhere in the selected records.

## Earlier studies and paused experiments

The notes below document the preceding research round. Plans recorded
there describe the experiments at that point. The current round uses
separate data and protocols.

The [device time allocation](supplement/research-draft/resources.md)
keeps the full primary samples. The ranking study uses one model,
the feedback transfer uses 24 starts, and the next-action transfer
uses the time remaining after the 192 primary contexts.

[Five edit locations from one token](supplement/research-ranking/README.md).
When a tool exposes first-token scores, we can rank multiple labels
without asking the model to write a list. We will compare both approaches
on 201 issues, including 57 additional repositories. A lexical shortlist
reduces the median view from 373 nonblank rows to 54. The [zero-call search](supplement/research-ranking/coverage.json) hits
70 issues with five guesses. The short view loses all visible targets
on 57 issues, which count as misses. A [separate CUDA pilot](supplement/research-colab/README.md)
timed eight requests. We will use a fresh local run for the comparison.

[18 · Can a repair agent skip the first request?](preprints/18-first-request.pdf)
On 384 new Python problems the controller [chose its 334 first
requests](supplement/research-colab/routing.json) before inference.
The [paired audit](supplement/research-gate/README.md) measured each
omitted reply separately. Solves rose from 152 to 169 on the 7B
model and 140 to 154 on 4B. Calls per solve fell 21.77% and 20.93%.
Each reader also accepted nine more proposals that failed reserved
tests. Reusing the 50 requests for feedback added just three and
two solves respectively, at higher serial cost.

[Can a new filename predict a whole tool call?](supplement/research-draft/archive.md)
On 4,701 held-out trajectories a fixed draft matched the entire next
assistant reply in [23,607 of 25,144 eligible cases](supplement/research-draft/archive-test.json),
including its stop token. That covers 7.88% of model turns and 1.59% of
generated tokens. An [independent count](supplement/research-draft/independent.py)
confirmed every match. The [external check](supplement/research-draft/README.md)
found 21,919 matching actions on SWE-smith, including 16,285 with
extra prose. A match on arguments alone can overstate how much of
a reply is predictable. We are [testing verification speed](supplement/research-draft/design.md)
using two local models. In a [24-case pilot](supplement/research-draft/live.md),
the two readers preferred different JSON formats. A confidence check
prevented one change to the 4B reader’s reply. The [format and threshold](supplement/research-draft/live.sha256)
are fixed for the 192-case study. A [timing sensitivity analysis](supplement/research-sensitivity/README.md)
will check how much verification depends on the acceptance rate, method
order and prefill time in both live decoding studies. Predictions
authorize no action.

[When a repair model repeats a failed program](supplement/research-retry/engineering.md).
Of 180 feedback retries in paper 15, the model repeated the entire
failed answer on 137. Those copies used [78.82% of retry generation
time](supplement/research-retry/prior.json). The [next comparison](supplement/research-retry/design.md)
checks whole answers in a single pass. It also tests whether a second
choice at a token can repair an otherwise repeated failure. On 201
[engineering checks](supplement/research-retry/live.md), the chosen
margin accepted 123 proposals, all matching historical reply text.
The live comparison will check token equality and time on fresh problems.
There are 218 failed first replies among the 384 new 7B answers.
All 218 enter the paired comparison. A [separate policy](supplement/research-recurrence/protocol.md)
uses the length and stopping status of the first reply to decide
whether to spend time on verification. Its choices are fixed before
any comparison on the new retries.

[Where should local search go in a two-request repair loop?](supplement/research-order/protocol.md)
This planned analysis uses the same first answers and feedback replies
as the two repair experiments above. It asks when moving a search to
the front can displace a successful answer. A [checked replay](supplement/research-order/implementation.md)
bounds what can change when some retry outcomes are missing. No extra
inference is needed.

[23 · When can a coding agent reuse a file view?](preprints/23-file-ranges.pdf)
A same-path write check returned 34 wrong answers on 8,037 reuse
attempts. With validated file versions, the [range study](supplement/research-reread/README.md)
bounds avoided host reads at 423–7,412 of 45,593 under its serialized
change model. Combining several views adds only 8–309 reads beyond
a single containing view. Untracked background writes erase the lower
bound. The model still sees the full answer.

[24 · When several local repairs pass the examples](preprints/24-stable-edits.pdf)
On the same 384 problems, [allowing some ambiguous edits](supplement/research-guard/README.md)
reduced requests from 334 to 312 and added six solves on each reader
in replay. Nine of 22 additional proposals failed the audit. A different
control required the candidate programs to agree on perturbed inputs.
It made 18 additional skips, three of them wrong. The direct difference
in solve rates between these two rules is inconclusive.

[22 · Can the replacement predict the rest of an edit?](preprints/22-edit-suffix.pdf)
Earlier file views let a decoder predict 5,273 complete suffixes in
13,362 opportunities after the new text was written, against 2,615
when the proposed old text had to keep the same line count. Counting
partial prefixes reversed the ranking. The [two-harness transfer](supplement/research-inverse/README.md)
confirmed the value of matching both boundaries. The extra gain from
a revised fallback was inconclusive.

[25 · Can request and reply share a compressor?](preprints/25-shared-compression.pdf)
Across 299,479 turns, folding consecutive labels and sharing one
Zstandard level 3 history reduced total bytes 2.13% against two
ordinary level 9 streams. Folding alone at level 9 cut 5.08%, with
a reduction in all 4,701 episodes. The restored bytes are identical.
[The observations](supplement/research-duplex/test.json) measure traffic
under simulated transport, with unchanged model tokens. A
[second replay](supplement/research-duplex/README.md) reproduced all
six repeated comparisons. On [145,788 remote tool calls](supplement/research-duplex-transfer/README.md),
sharing history at level 3 saved 6.61% and 6.01% in the two harnesses.

[26 · How much does it cost to remember an edit?](preprints/26-edit-spans.pdf)
A [compact reference to an immutable source file](supplement/research-spans/README.md)
restored 1,541 edits byte for byte. The event records with replies
used 17.74% fewer Qwen tokens than native events. Across all requests
the simulated cost fell only 0.064% if the conversion happened
immediately. Waiting a turn raised cost by 0.027%.

[Can fresh examples prevent a bad local repair?](supplement/research-review/protocol.md)
The next study sets aside up to 256 unused problems. It compares
repeating the four known examples with asking for one, four or eight
new checks before keeping a local proposal. The final audit uses a
separate pool.

[Were bad row numbers actually used?](supplement/research-lineage/protocol.md)
The archive study separates the particular two-sided truncation in
paper 14 from older displays that kept only the prefix or added a
blank line. It looks for a subsequent operation on the same path.
An address match alone cannot establish what influenced the agent.

[Can a test runner explain a failure without repeating it?](supplement/research-verdict/protocol.md)
The runner currently checks an answer and launches a second worker
after failure to prepare feedback. A three-way comparison measures
the savings from sharing the worker or remembering its first failure.

## Contents

| PDF | Question |
| --- | --- |
| [01 · Canopy: buying time with a shared prefix](pdf/01-canopy.pdf) | When should the other workers start? |
| [02 · The price of a second window](pdf/02-second-window.pdf) | What does it cost to put every pair of files together? |
| [03 · Reasoning across an expired prefix](pdf/03-expired-prefix.pdf) | Can a model switch preserve earlier reasoning after the cache expires? |
| [04 · What is a second trajectory worth?](pdf/04-second-trajectory.pdf) | When two branches find different fixes, which ones survive the merge? |
| [05 · The coverage ceiling](pdf/05-coverage-ceiling.pdf) | How can reproducing 31,692 records save less than ten cents? |
| [06 · One missing import](pdf/06-missing-import.pdf) | When does repeating evidence help more than reading another file? |
| [07 · The price of a passing patch](pdf/07-passing-patch.pdf) | If an editor can retry an empty patch, which prompt should go first? |
| [08 · What survives a model handoff?](pdf/08-handoff.pdf) | Can a receiver use the history of an unsuccessful repair? |
| [09 · When do two files need to share a context window?](pdf/09-joint-context.pdf) | Why can two correct drafts be impossible to combine? |
| [10 · When the repair model never sees the edit](pdf/10-repair-controls.pdf) | Which failed repairs ever reached the model? |
| [11 · Can a rejected program identify the right repair?](pdf/11-rejected-program.pdf) | Can a failed answer help select a passing edit and save a retry? |
| [12 · How much time can perfect tool-result prediction save?](pdf/12-lookahead.pdf) | How much of the wait between calls can early generation hide? |
| [13 · Who should submit the patch?](pdf/13-finalization.pdf) | Can the harness issue a fixed final command after inspecting the patch? |
| [14 · Can a coding agent trust a line number?](pdf/14-addresses.pdf) | What must a tool preserve when it cuts out the middle of a file? |
| [15 · Where should a coding agent search after a failed repair?](pdf/15-repair-search.pdf) | What would the retry displaced by a local edit have done? |
| [16 · How many tokens does a row address need?](pdf/16-row-labels.pdf) | Will a model use the shortest labels correctly? |

## Decisions for a coding agent

- **Can a tool use shorter labels?** In [16](pdf/16-row-labels.pdf),
  single-token labels cut input by 15.15% across 144 real issues. The
  main cost-per-hit comparison was inconclusive. On the 4B reader,
  spreadsheet labels raised strict hits from 13 to 26. A separate
  [fallback](supplement/research-handles/recount.json) using identifiers
  and lexical ranking reached 41. A keyword search alone reached 22.
  A local label only works when bound to the exact view that issued it.

- **When should a repair agent retry?** In [15](pdf/15-repair-search.pdf),
  searching the original after a failed rewrite and requiring one passing
  variant reduced calls from 592 to 563 and raised verified repairs from
  242 to 266 in replay. Calls per solve fell 13.48%. Two more proposals
  passed the examples and failed the reserved checks. On 164 injected bugs,
  only three retries were avoided. The [controller](supplement/research-splice/controller.md)
  uses visible checks, with independent review still needed.

- **Can the next tool use this address?** In [14](pdf/14-addresses.pdf),
  counting omitted line breaks raised correctly placed insertions from
  96 to 192 out of 192 on a balanced set of head and tail probes. The
  [OpenHands patch](supplement/research-address/openhands-line-addresses.patch)
  fixes the address. In a [separate probe](supplement/research-address/neighbors.md),
  all twelve lines matched on reread and an insertion still landed 294
  lines early. With a selection bound to one immutable view, the
  [host translator](supplement/research-address/translation.md) also
  placed all 1,347 deliberately displaced probes using an unchanged
  editor. The [adapter](supplement/research-address/codec.md)
  removes padding while preserving every code character. Across 62,632
  historical views, unpadding saved 8,115,492 tokens on each of two
  tokenizers. [Regenerating the original views](supplement/research-toolrounds/README.md)
  recovered every byte. On a [second reader](supplement/research-address/README.md),
  compact corrected calls ran faster on 95 of 96 files, yet correct
  answer pairs fell from ten to five under the same fence-tolerant rule.
- **When can a harness finish the job?** In [13](pdf/13-finalization.pdf),
  matching a complete preview to the final artifact could eliminate at
  least 808 of 21,140 calls under a patch-only contract. The conservative
  replay reduces calls per pass by 3.50% for single-prompt Terra runs.
  The estimate falls to 0.83% on the three-prompt protocol, with an
  interval that includes zero.
- **What should separate readers return?** In [09](pdf/09-joint-context.pdf),
  each reader answered its own question correctly, yet merging the two
  drafts failed on 8 of 24 synthetic CI configurations. Changing one
  default made the answers sufficient in all 24. A single request with
  both files passed all 24 at lower estimated cost.
- **When should the editor change views?** In [10](pdf/10-repair-controls.pdf),
  the single-file path sometimes ranked a file first but proposed edits
  only elsewhere. Switching to a multi-file view when the first file
  lacked an edit recovered 26 DeepSeek and 30 Qwen resolutions across
  413 issues in replay. None of those gains had a recorded single-file
  repair prompt.
- **Is it worth predicting tool results?** [12](pdf/12-lookahead.pdf)
  derives a ceiling at any lookahead depth. On 20,121 recorded coding
  calls, even perfect one-step prediction could save at most 8.62% of
  summed serial time after excluding arbitrary idle waits. The
  [offline calculator](supplement/research-lookahead/README.md) accepts
  new timings without prompts or tool contents.

## Verify the measurements

Run `python3 -B supplement/verify_studies.py` from this directory to
[check the completed studies offline](supplement/README.md). The checks
use Python 3.11 or later and a temporary folder. They never issue a
model request or execute a recorded task program. For papers where
only aggregates survive, the verifier checks selected arithmetic and
cross-table totals. Full reconstruction has separate requirements.

## Build

Run from the repository root with [uv](https://docs.astral.sh/uv/) and
TeX Live. The build uses `latexmk`, pdfLaTeX, the AMS packages,
`booktabs`, `hyperref`, TikZ/pgfplots, `microtype`, Latin Modern and
CM-Super. The checked-in PDFs were built with TeX Live 2025.

```sh
uv run --no-project build.py      # PDFs, combined PDF and dist/boxing-day-2026.zip
uv run --no-project build.py 06   # just one standalone paper
uv run --no-project verify_volume.py  # audit the complete collection
python3 -B package_sources.py --verify-pdfs  # rebuild one manuscript at a time
```

`build.py` pins PyMuPDF inline. Once cached, add `--offline` before the
script name. Each numbered manuscript in `src/` is self-contained.
A full build checks for consecutive numbering, sets fixed timestamps and
derives each PDF identifier from its LaTeX source. It writes standalone
papers to `pdf/`, binds them with bookmarks and links into
`pdf/hosted-inference-notes.pdf` and packs all PDFs at the top level of
the ignored `dist/boxing-day-2026.zip`. Passing one or more paper numbers
rebuilds only those standalone PDFs. Building the papers never calls a model.

[The source packager](package_sources.py) writes a separate `.tar.gz`
for every manuscript under `dist/manuscripts/`, plus `SHA256SUMS` and
a ZIP of the packages at `dist/manuscripts.zip`. Each compressed tar
contains only its standalone LaTeX file and inline bibliography, following
[arXiv's TeX guidance](https://info.arxiv.org/help/submit_tex.html).
With `--verify-pdfs` each paper compiles in an empty folder and its PDF
must match the checked-in bytes. Omit the flag to package on another
toolchain. This step does not upload or submit anything.

[The offline audit](verify_volume.py) compares each standalone page with
its counterpart in the collection, including the rendered page, text,
bookmarks and link destinations. It also checks font embedding, README
links to the papers and the contents of the local ZIP when present.
