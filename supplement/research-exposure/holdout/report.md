# Two correct drafts can lose the answer

**Seeing both configuration files improved final answers from 7/12 to 12/12 at equal source exposure. But no reader needed both files if the readers exchanged the right intermediate results.** That also worked on all 12 tasks. One compact request was cheaper still.

## What changed from the earlier pilot

This is a synthetic CI migration using the real [wildcard-match 5.1.6](https://github.com/axtgr/wildcard-match/tree/a33212e42b8d054c8322b15167c6a8dbadb04b51) library ([ISC](https://github.com/axtgr/wildcard-match/blob/a33212e42b8d054c8322b15167c6a8dbadb04b51/LICENSE)). I generated 12 fresh rollout configurations before prompting, without selecting for outcomes. Each had two files: which changed paths affect which areas, and which jobs those areas require. Readers had the actual matcher, application code, public defaults and their assigned files. They had to replace the planner with a seven-entry cache that unions the jobs for the changed files.

I froze the seed, assignments, prompt and script hashes, answer rules and endpoint in [protocol.json](protocol.json) before dispatch. After collecting responses, I ran the real package under Node 22.14.0 on every nonempty subset of seven paths. A rollout passed only if **all 127 checks** matched. Readers knew the input domain but saw no checks or reference outputs.

## Same files, different neighbours

A and C each held six path files, B and D six job files. `AB CD BA DC` repeated the first partition. `AB CD DA BC` shared the first two replies and crossed the second pair. Both showed each file twice, once in each position: 10,376 source tokens, plus instructions and harness overhead. Six tasks started together, six apart.

For each task, prefer a draft made with both files. Otherwise each side uses the published defaults for its missing file. Merge the drafts per path: keep changes against the default, preferring the path reader on conflict. Vote on repeated drafts, breaking ties by schedule order.

| Policy | Tasks | Checks / 1,524 | Calls | Estimated USD |
|---|---:|---:|---:|---:|
| Initial pair, merge final drafts | 7/12 | 1,426 | 2 | 0.1275 |
| Repeat, merge final drafts | 7/12 | 1,426 | 4 | 0.2518 |
| Cross, use joint drafts | 12/12 | 1,524 | 4 | 0.2488 |
| Initial pair, compose intermediate results | 12/12 | 1,524 | 2 | 0.1275 |
| Only separated readers per task, merge final drafts | 3/12 | 1,346 | 4 | 0.2488 |
| Same separated readers, compose intermediate results | 12/12 | 1,524 | 4 | 0.2488 |
| Same intermediate results, hosted merger | 12/12 | 1,524 | 5 | 0.2804 |
| One compact request | 12/12 | 1,524 | 1 | 0.0779 |

Crossing rescued `t02`, `t05`, `t08`, `t09` and `t10`; `t07` already passed. Choosing the path draft alone on split tasks instead would score 8/12; choosing the jobs draft scores 7/12. **Every source reader was correct for its own snapshot.** The failures came from combining answers computed with different defaults.

## What vanished in the merge

In `t02`, a contract edit affects both shared code and the web app. Under default job rules, shared code already runs everything. Adding the web app therefore changes nothing in the path reader's final draft. But the new job policy runs the browser check only for web changes. The jobs reader sees just the default shared classification and omits that check. Removing the web subscription leaves both partial drafts identical but changes the true answer.

A [retrospective enumeration](ambiguity.json) of all 8,640 allowed configurations found that three of the six initially split tasks had two possible correct caches consistent with the same two perfect drafts. The other three were identifiable given the generator. The five observed rescues are not a lower bound on what any merger must lose.

The successful interface passed **seven affected-area masks and three single-area job masks per task**. The caller combined them by bitwise union. For the strict separation test, I used only the two readers who each saw exactly one of that task's files, discarding its joint reader. A fresh model also succeeded given just the intermediate results and instructions (260 prompt tokens before overhead). No original configuration or final draft went to that merger.

## Cost and limits

Removing JSON whitespace reduced the full source from 3,468 to 2,658 tokens, below the 2,816-token experimental source allowance. The compact request cost about **0.65 cents per rollout**. The first two readers' intermediate results cost 1.06 cents per rollout and required no more calls. Rows reuse responses. Eight fresh GPT-6.3 Astra Max calls completed, no retries or recorded cache hits. Total estimated spend: **$0.483** at [standard rates](https://developers.openai.com/api/docs/pricing), including reasoning, excluding local work.

This tests a known, lossless interface. The rules combine by union; in production a caller able to run this planner could build the cache directly. The 12 variants share one application, seven paths and batched readers. The 127 checks per task are determined by seven singleton cases. This pilot cannot establish that models can discover a sufficient interface, that arbitrary code can be decomposed this way, or that joint visibility improves general repository QA.

## Reproduction

Run from this folder with `uv`. Use a fresh private directory outside the deliverable. `live` uses eight hosted requests via an already configured OpenCode CLI and refuses to retry a used directory. `ambiguity.py` is an offline diagnostic. [results.json](results.json) records task outcomes, counters and prices; predictions and upstream source are excluded.

```sh
work=$(mktemp -d)
uv run --no-project experiment.py prepare "$work"
uv run --no-project experiment.py live "$work"
uv run --no-project experiment.py score "$work"
uv run --no-project ambiguity.py "$work"
```
