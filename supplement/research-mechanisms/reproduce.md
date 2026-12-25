# Evidence and reproduction

## Run

From `research-mechanisms/`, `python3 -B score.py` recomputes [results.json](results.json) offline from four included numeric ledgers. No packages, credentials or program execution needed for scoring. For a fresh replay (macOS, `uv`, public downloads ~1 GB):

```sh
data=$(mktemp -d)
export UV_CACHE_DIR="$data/uv"
for suite in he apps; do
  uv run --no-project --python 3.13 prepare.py "$data" "$suite"
  uv run --no-project --python 3.13 python -B replay.py "$data" "$suite" --workers 2
  uv run --no-project --python 3.13 python -B replay.py "$data" "$suite" --wide --workers 2
done
python3 -B score.py
```

`$data` is disposable and holds the downloaded inputs. [prepare.py](prepare.py) pins versions and digests. [replay.py](replay.py) starts a fresh isolated Python 3.13 process per problem. [worker.py](worker.py) seals it with macOS `sandbox_init` (deny default, file/network self-checks) before loading the problem, restricts imports/builtins and caps resources. Use only the pinned data. Time limits and wall times can vary with machine load. `--wide` is a post-primary stress run removing the 192-edit cap, keeping the same grammar and 600-node input guard. All triggered inputs produced edits.

## Measurement

* **Injected errors.** [Excision Score](https://arxiv.org/abs/2510.21537) predictions, [11 Feb 2026 snapshot](https://huggingface.co/datasets/WhyDoYouCare/HumanEvalFixPredictions/blob/7b3941e2196a1eaf97977e2584598db3d8f0ebb1/README.md), matched exactly to [HumanEvalPack Python](https://huggingface.co/datasets/bigcode/humanevalpack/tree/9a41762f73a8cb23bb5811b73d5aab164efcf378/python). All 2,460 starts, three rotations per model/bug. Identical triplets on 164 Claude, 164 Gemini, 124 GPT‑4o, 113 mini and 117 nano bugs. These are saved outputs, not independent network retries. The authors supplied instruction and code; the local tool additionally uses `example_test`. Six empty; strip the stray prefix on #119. No green-source rewrites. No selection from original grades.
* `blind` = [HumanEval+ v0.1.10 NoExtreme](https://github.com/evalplus/humanevalplus_release/releases/tag/v0.1.10), base and extra, deduplicating argument representations and removing exact visible repeats: 123,432 inputs. Compare with the separate canonical implementation, float tolerance and [root residual check](https://github.com/evalplus/evalplus/blob/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e/evalplus/eval/__init__.py). `joint` additionally requires visible and Pack tests; Pack alone agreed with 2,457/2,460 archive labels. Only #32's reference failed the residual audit; `checks.calibrated` excludes it. Two seconds per blind suite, eight for #139 after the reference exceeded two. Results are this harness's, not official leaderboard scores.
* **Natural failures.** [ICLR 2024 archive](https://arxiv.org/abs/2306.09896), `gpt-4-0314`, linked by task ID to [APPS](https://huggingface.co/datasets/codeparrot/apps/tree/0f10e424e13e1c2a69f851e153097b71b6734a1f/all/test). Of 300 problems, 115 lacked enough distinct short examples, five had a long prefix, two used function calls, three were out of scope. Five seeded disjoint pairs from 50 per task. `blind` = all 5,417 retained later inputs (deduplicated by whitespace tokens, ≤4,096 combined characters per pair); compare output tokens, one second per suite. Joint also requires first three. 13/875 initial grades differed from the source, whose [executor is unavailable](https://github.com/theoxo/self-repair/blob/fcda7a193a732d89fc1f610074c719682228fbc4/src/apps/apps.py). Omitting pairs with either timeout or archive disagreement in separate checks leaves the full-grammar calls/solve bound at 7.10% or 6.94%. Secondary feedback arm uses the first saved repair on 437 failures with an early archive error, otherwise fresh; feedback exposure cannot be perfectly reconstructed. Public task text may itself contain examples. Held out from selection does not mean absent from pretraining.
* [decoder.py](decoder.py) changes one AST slot: operators, constants, variables, expression simplifications, shifts, statement removal, etc. Reparse and rerun survivors. Use up to 32 unlabeled local perturbations (e.g. reverse, shorten, change a number). Exceptions are one symbol; probes may be outside the contract. Hamming distance, grammar-order ties. One-question lookup minimizes sum of squared bucket sizes. Candidate checks/probes: 15 ms, model visible verification: 250 ms. A timeout fails the check. Agreement is finite evidence; eight of the 67 agreeing injected lists contained both joint passes and failures.
* [score.py](score.py) includes the cheapest grammar tier, three-draw retry, first-only rescue and forced projection. `rescue-*` follows a single failed answer; `tail-*` follows the final failed retry. `added`/`displaced` compare against retry. Confidence intervals resample problems, retaining repeated starts together, 5,000 draws. Archived responses are fixed; no claim about current model effectiveness.

## Oracle calculation in paper 11

`score.py` computes the hypothetical bounds after scoring the implementable
policies. In `results.json`, open `apps-wide → gpt-4-0314 → ceiling`.
`retry_oracle` counts each retry used and enumerates attainable pairs of
call counts and joint solves. Start with all first calls and all ordinary
outcomes outside the eligible lists. For each eligible list, add either
the best local verdict at zero extra calls or the saved retry verdict
at one extra call. Keep each distinct pair once and minimise calls per
solve using exact fractions. This requires hidden outcomes.

`free_calls_per_win_bound_pct` waives every eligible retry while retaining
all retry-only wins. `prepaid_first_call` repeats both calculations using
only retries and additional solves. After removing pairs with archive
disagreements, the full-grammar bound counting paid calls is 6.33%.
Removing timeouts separately gives 6.46%. Both calculations keep the
ordinary policy unchanged on empty lists.

## Price and latency sensitivity

Hypothetical [OpenAI standard short rates](https://developers.openai.com/api/docs/pricing), USD per million tokens: Astra 6.3 fresh/output/write/hit 8/40/10/0.40; Luna 0.10/0.50/0.125/0.01. Base: source + instruction or APPS question (`o200k_base`) plus 96 input tokens per call; for feedback add draft length + 128. Output = re-tokenized HE prediction or APPS ledger count (includes repair explanation), plus 256 assumed reasoning tokens. No cache in base. [4,096-token prefix](https://developers.openai.com/api/docs/guides/prompt-caching) variants charge first write or existing hit, then hits. Also text-only and cheap Luna, warm prefix, ≤32 generated tokens, no reasoning, 10× local work. Same outcomes by assumption.

Charge 2% independent transient failures at full cost to success; 0.65 s startup + generated/70 seconds and 80 ms coordination per attempt. Add measured local verification, process overhead, applicable search/projection, and 250 ms assumed final check; price local and coordinator time at $0.10/hour. Offline withheld grading is research expense only (`diagnostics.replay_s`); failed attempts and abstentions are charged. No human review price. Results are serial; no latency overlap assumed.

## Dated primary-source checks

Provider histories and breakthroughs **25 Nov–25 Dec 2026**; related releases **26 Sep–25 Dec**, inclusive. Searched the primary changelogs, [monthly arXiv listings](https://arxiv.org/list/cs.SE/2026-12?show=2000), GitHub and PyPI directly. General web search was unavailable. Selected matches:

* [OpenAI, 11 Dec](https://developers.openai.com/api/docs/changelog.md): Astra 6.3 and up to 24-hour persistent reasoning. Its [minimum low effort excludes top logprobs](https://developers.openai.com/api/docs/guides/deployment-checklist). [Claude, 9/21/22 Dec](https://platform.claude.com/docs/en/release-notes/overview): async tools, Sonnet/Opus 5.6, resumable messages. [Gemini, 3/18 Dec](https://ai.google.dev/gemini-api/docs/changelog.md): cache-preserving tool updates on supported Interactions models, Helium GA. Plain returned code suffices; resuming a truncated answer is an important live control.
* [FlowAgent, 5 Oct](https://arxiv.org/abs/2610.07289) already abstains around generate/validate. [Cosmic Ray, 10 Nov](https://pypi.org/project/cosmic-ray/8.9.0/) and [mutmut, 2 Dec](https://pypi.org/project/mutmut/3.10.0/) supply mutations; [CrossHair, 11 Dec](https://pypi.org/project/crosshair-tool/0.0.118/) can [find differentiating inputs](https://github.com/pschanely/CrossHair/blob/6af4590bb3befb8c65665922885e5d6abfe2e072/doc/source/diff_behavior.rst). Dates are package releases, not invention dates.
* [Code judges, 3 Dec](https://arxiv.org/abs/2612.05399) identifies how few pools leave a real choice. [Diagnosis probes, 6/11 Dec](https://arxiv.org/abs/2612.09483) distinguish two patches. [Remask to Repair, 16 Dec](https://arxiv.org/abs/2612.26721), [code, 18 Dec](https://github.com/TalOved1/RtR/tree/df246d4e1426e1c06927a9d1d561d2714ae25fb8), is the closest cascade: Qwen FIM then rewrite, 93.9% vs 93.3% in 5.7 vs 14.9 s on HumanEvalFix. Different oracle, inference access and hardware. [Error transfer, 22 Dec](https://arxiv.org/abs/2612.37761) cautions that drafts propagate mistakes; [PCRR, 24 Dec](https://arxiv.org/abs/2612.41320) targets regressions after partial success.
* Older precedents: [Angelix](https://github.com/mechtaev/angelix), [Learn2Fix](https://github.com/mboehme/learn2fix), [AlphaCode](https://arxiv.org/abs/2203.07814), [Python Code Validator, 17 Aug snapshot](https://github.com/jkanselaar/python-code-validator/blob/6cff782531f0e220c75a90c7eb2fccddf74056a4/BENCHMARK.md). The tested distinction is using a **rejected single completion as counterfactual labels for a separate, locally synthesized list**. No claim of priority. In the prior local work, Cutline witnesses information loss, Splicer learns repeatable parsers, Aperture extrapolates repeated edits, and the regression replay classifies already-submitted patches. This experiment needs only a single current bug and its examples.
