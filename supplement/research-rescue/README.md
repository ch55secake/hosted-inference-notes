# Who Should Submit the Patch?

Supplement to paper 13 · 26 December 2026

An agent creates a patch, checks it, then sends it with a prescribed command.
How often can the harness take over that final step? On 559 held-out SWE-Bench
Pro issues, an exact match between a complete inspection output and the patch
would let the harness omit at least 808 of 21,140 GPT-5.6 Terra API calls.
The conservative replay gives **3.50% fewer calls per passing attempt**.
This result depends on the submission protocol and on how often the agent
continues editing. The same calculation gives a negative lower bound on
GPT-5.4 mini.

[Protocol](protocol.md) · [Development](development.json) · [Held-out results](heldout.json) · [Independent checks](corroboration.json) · [Online logic](guard.py)

[Three-prompt check](split-transfer.md) · [Transfer results](split-heldout.json) · [Communication audit](scope.json) · [Joint bounds](joint.json)

## What the replay establishes

All four models were attempted three times per issue. The development set
has 140 issues. A dataset preview displayed one additional issue. We set it
aside before scoring and show the sensitivity including it in
`including_preview_row` for Terra. The local [hash manifest](freeze.sha256)
covers the analysis plan and code as they stood before opening the holdout.
This is an internal freeze. The duplicate-artifact, timing and example audits
in [corroborate.py](corroborate.py) followed scoring.

For the Terra attempts, the upstream verifier records 894 passes out of
1,677. The table charges every eligible, uncertain positive result as a lost
pass and credits only identified savings. Each comparison starts from the same
archived baseline. Rows overlap.

| Rule | Calls at most | Passes at least | Fewer calls per pass | Lower model cost per pass¹ |
| --- | ---: | ---: | ---: | ---: |
| Archive | 21,140 | 894 | — | — |
| After a no-tool error | 21,053 | 894 | 0.41% | 0.24% |
| After a complete preview | 20,332 | 891 | **3.50%** | 2.04% |
| After a header check | 20,024 | 889 | 4.75% | 2.79% |
| Delegate structural inspection too | 18,658 | 869 | 9.20% | 4.63% |
| Same writer, any nonempty patch | 18,325 | 869 | 10.82% | 5.80% |
| Broader writer, any nonempty patch | 18,002 | 863 | 11.78% | 6.42% |

¹ Repriced historical tokens. The last two diagnostics relax the artifact
rules. They remove more calls. All 136 additional cases admitted by the first
shortcut have new-file or deleted-file headers. They fail the deliberately
narrow requirement that an edit have both an old and a new regular source
path. Structural validation serves that requirement. The table supplies no
evidence that it improves test results.

Replacing the final command in hindsight, including any consecutive
no-tool errors immediately before it, would cover 1,878 calls in the
1,674 runs with matching submission digests. That is 8.88% of the total.
Automating inspection as well can go beyond this limit.

The replay assumes fixed earlier behavior, no model-visible changes on
fallback, isolated immutable patch bytes, successful local dispatch, and a
stable grade for the same artifact in the same task environment. The original
prompts required three separate tool calls. The proposed harness performs
those steps separately and needs authorization to accept structural checks
as sufficient. Do not use this method where human or model sign-off, tests,
policy checks, or further user conversation must still occur. An existing
deterministic submitter doing the same work has no additional saving here.

Among the 746 Terra previews that save calls, 734 contain the complete
patch in the result normally returned to the model. All 746 contain it
in the untruncated inspection output available to the harness. In 628
cases the final reply contains nonempty assistant text. The saved calls
would also remove that text. Sending a patch alone is insufficient when
the workflow promises an explanation.

## Three-prompt check

After the main experiment we wrote a [separate plan](split-transfer.md)
for the [Split trajectories](https://huggingface.co/datasets/JetBrains-Research/SWE-TaskFlow-SWE-Bench-Pro-Trajectories/tree/a5ec6ad8428715a689ee62cf7cef82334773c958/data/split_prompt).
The [task specification](https://huggingface.co/datasets/JetBrains-Research/SWE-TaskFlow-SWE-Bench-Pro/blob/5d13d3f8b2bb6d44e123c4ba4962104d7d10de66/README.md)
fixes three scheduled issue prompts. A [second manifest](split-freeze.sha256)
pins the extractor and [development results](split-development.json) before
analysis of the 559 shared test issues. We charge the entire conversation,
leave the first two submissions untouched, and arm the guard at the third
request. A credited case requires all three incremental and cumulative
patch digests and byte counts to match.

| Terra policy | Calls at most | Passes at least | Fewer calls per pass | Paired 95% issue interval |
| --- | ---: | ---: | ---: | ---: |
| Archive | 45,236 | 915 | — | — |
| Preview | 44,372 | 905 | 0.826% | −0.003 to 1.511% |
| Preflight | 43,125 | 888 | 1.768% | 0.517 to 2.865% |

All 1,677 attempts enter the table. Nine never received the third prompt.
Nine missing verdicts receive zero passes. Both policies miss the original
thresholds. The same issues appear again, so these estimates describe a
change in interaction protocol.

## A joint bound after scoring

The prespecified analysis charges every possible loss without assuming
that any uncertain calls are avoided. A lost pass would actually require
an early submission. In Single, the three passing Terra attempts at risk
under preview still had 3, 4 and 4 calls left. Losing all three would
therefore mean removing at least 819 calls. Across the 13 unresolved
decisions a total of 44 further calls and ten gains are possible.
This puts the relative reduction in calls per pass between **3.55% and
5.09%** on the fixed archive, conditional on the same assumptions.
The interval bounds missing outcomes. The paper's bootstrap intervals
address sampling variation in the original conservative endpoint.

## Reproduction

From this directory, use Python 3.11 or later for the aggregate verification.

```sh
python3 -B verify.py
```

For a reconstruction with Python 3.13 and [uv](https://docs.astral.sh/uv/),
set aside several GB in a temporary directory. The upstream download is
1,485,909,087 bytes in 15 files. The following commands retain temporary
commands, patches and tool outputs in that directory. Do not commit them.
They parse public records only. They never call a model, rerun a benchmark
test or execute a downloaded action.

```sh
DATA="$(mktemp -d)"
export PYTHONDONTWRITEBYTECODE=1
uv run --no-project --python 3.13 test_guard.py
uv run --no-project --python 3.13 test_split.py
uv run --no-project --python 3.13 fetch.py "$DATA"
uv run --no-project --python 3.13 split_fetch.py "$DATA"
for GROUP in dev held; do
  uv run --no-project --python 3.13 extract.py "$DATA" "$GROUP"
  uv run --no-project --python 3.13 score.py "$DATA" "$GROUP"
  uv run --no-project --python 3.13 report.py "$DATA" "$GROUP" > "$DATA/$GROUP.json"
  uv run --no-project --python 3.13 split_transfer.py "$DATA" "$GROUP" > "$DATA/split-$GROUP.json"
done
uv run --no-project --python 3.13 corroborate.py "$DATA" > "$DATA/audit.json"
uv run --no-project --python 3.13 scope.py "$DATA" > "$DATA/scope.json"
uv run --no-project --python 3.13 joint.py "$DATA" > "$DATA/joint.json"
cmp development.json "$DATA/dev.json"
cmp heldout.json "$DATA/held.json"
cmp corroboration.json "$DATA/audit.json"
cmp scope.json "$DATA/scope.json"
cmp split-development.json "$DATA/split-dev.json"
cmp split-heldout.json "$DATA/split-held.json"
cmp joint.json "$DATA/joint.json"
```

- [fetch.py](fetch.py) validates the pinned files against [sources.json](sources.json).
  [extract.py](extract.py) joins the reported token totals to the regular
  responses and error records. Response costs are available separately on
  the three OpenAI model series.
- [guard.py](guard.py) contains the dependency-free, opt-in decision logic.
  It returns a fixed dispatch string or abstains. It never sends anything.
  Only the online command, tool status, inspection output and current snapshot
  are inputs. The caller has to isolate the workspace and preserve snapshot
  identity. An artifact filter cannot ascertain the author's full intent.
- [audit.py](audit.py) reconstructs a past snapshot for the early handoff
  only, assuming ordinary tool behavior and no concurrent writes. It is a
  narrow analysis heuristic for these traces. Never use it as an execution
  permission check. The main preview comparison needs no shell classifier.
- [score.py](score.py) credits a preview only if the exact submit follows,
  allowing intervening format errors explicitly reporting no tool invocation.
  The selected bytes must match. [report.py](report.py) computes lower
  endpoints of relative savings and paired percentile intervals. All three
  runs of one issue stay together, with separate whole-repository resamples.
- [corroborate.py](corroborate.py) parses Terra directly from Parquet, joins
  the tools a second way and uses the same online implementation. It checks
  all 746 credited previews against both submitted and cumulative patch digests.
  It also checks the error-only rule in the normalized archive. The timing
  fields describe historical intervals from inspection result to model receipt,
  which include any intervening error and scheduling. They are not measured
  reductions in end-to-end latency.
- [scope.py](scope.py) counts omitted assistant messages, ordinary user
  requests, Git checks and whole-patch displays on Terra. Among the 531
  preflights flagged by the broad Git screen, 525 name a check and six
  name only a statistics operation.
- [split_fetch.py](split_fetch.py) fetches only the three Terra files in
  [split-sources.json](split-sources.json). [split_transfer.py](split_transfer.py)
  checks the incremental and cumulative artifacts and reuses the frozen
  guard and scorer for the final request.
- [joint.py](joint.py) sorts the remaining calls and prices at each possible
  lost pass, then optimizes over the number of losses. It reads the two
  shipped aggregate files for the original totals. [verify.py](verify.py)
  confirms the endpoints independently with a dynamic program over subsets.

## Reading the tables

Model keys T, L, M and G correspond to GPT-5.6 Terra, GPT-5.6 Luna, GPT-5.4
mini and Gemini 3.7 Flash. In each model section, `b` holds the original
totals. Policy `counts` record credited savings and pessimistic loss counts.
The per-repository vectors are original calls, model USD, passes, credited
calls, credited model USD, possible lost passes and attempts. The independent
audit histogram holds frequency, total calls, passes, credited preview calls
and possible lost passes per issue across all three repetitions.

The implied input, cached input and output prices per million tokens are
USD 2/0.20/12 for T, 0.20/0.02/1.20 for L, 0.75/0.075/4.50 for M and
0.75/0.075/3.75 for G. These are fixed sensitivity rates. The G scenario
does not reproduce every upstream price. Unitemized G errors earn no token
credit. Costs exclude local inspection, evaluation and any undisclosed
infrastructure attempts. The held-out M ledger has nine missing costs and
verdicts. They receive usage-based prices and zero passes. One development M
row also lacks a call count and is charged 250 calls and USD 10.

## Provenance and terms

Slinko, Golubev and Titov, [Coding-Agent Benchmarks Should Match Their
Users' Task Flows](https://arxiv.org/abs/2610.09633v2), provide the
[SWE-TaskFlow single-prompt release](https://huggingface.co/datasets/JetBrains-Research/SWE-TaskFlow-SWE-Bench-Pro-Trajectories/tree/a5ec6ad8428715a689ee62cf7cef82334773c958/data/single_prompt)
for [SWE-Bench Pro](https://proceedings.mlr.press/v306/deng26f.html).
The [dataset terms and provenance](https://huggingface.co/datasets/JetBrains-Research/SWE-TaskFlow-SWE-Bench-Pro-Trajectories/blob/a5ec6ad8428715a689ee62cf7cef82334773c958/README.md)
apply. The release grants no additional licence to source code, task material
or model outputs. It restricts model-development use and benchmark leakage.
No upstream patch, prompt, command transcript or grading test is distributed
here. This supplement contains original analysis and numerical summaries.
