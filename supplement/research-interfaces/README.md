# Can two correct answers still be impossible to combine?

25 December 2026 · Supplement to paper 09

**Yes. Change what the readers compute against.** In this CI example, two readers each solved their own problem perfectly. With the normal defaults they threw away a distinction that mattered in combination. Giving one reader a carefully chosen stand-in for its missing file restored the distinction, with the same output format. A single prompt containing both files still won on price.

[Exhaustive audit](audit.json) · [Frozen follow-up protocol](protocol.json) · [New measured usage and test results](pilot.json) · [Script](probes.py)

## Example

One file assigns paths to areas. The other assigns areas to CI jobs. For a pull request, union the areas for its files, then union their jobs and include any dependencies. There are three areas (web, API, shared) and three jobs (browser, unit, contract). Each fits in a three-bit mask.

One reader gets the new path rules with a stand-in job file. The other gets the new jobs with the default paths. Each returns **only the final seven job masks**, one for each path. Neither sees the other's new rules.

Normally a shared edit triggers every job. Adding a web subscription to a shared path then makes no difference to the first reader's answer. The second reader cannot see the new subscription. If the new job rules require a web subscription to trigger the browser check, the correct joint answer has changed but the two answers supplied to the merger have not.

Instead of the real job defaults, give the first reader this valid **probe**:

| Area | Default jobs | Probe jobs |
|---|---|---|
| Web | Browser | Browser |
| API | Unit | Unit |
| Shared | Browser, unit, contract | Contract |

The probe changes the three single-area job masks from `127` to `124`. The first reader's ordinary job output now also identifies the affected areas. The other reader's default paths already include a web-only, an API-only and a shared-only example at positions 1, 3 and 5. Those three job masks determine every combination because dispatch preserves unions. For each path, union the entries selected by the probe's bits. This works because of the planner's structure, not because seven digits can describe arbitrary code.

## An exact limit on any default-draft merger

The original [pilot](../research-exposure/holdout/report.md) draws 180 path specifications and 48 job specifications in a Cartesian product, each option tuple equally likely. Different specifications can behave identically. The audit checks the real planner and [wildcard-match 5.1.6](https://github.com/axtgr/wildcard-match/tree/a33212e42b8d054c8322b15167c6a8dbadb04b51) on all 127 nonempty path subsets for all 125 × 16 distinct pairs of behaviors. It retains the multiplicities of all 8,640 option tuples.

Let `n(d,y)` count how often two ideal drafts `d` should produce true joint cache `y`. A merger seeing only `d` can choose at most one answer at a time, so its best expected score is `sum_d max_y n(d,y) / 8640`. Randomizing cannot improve that average. Assume no seed, task IDs, other rollouts, formatting choices, explanations or side channels. This bound applies specifically to **correct** local drafts in the prescribed interface.

* Default pair: 848 different observed pairs; 592 have a unique target. The remaining 256 account for 2,628 configurations. Three pairs each permit nine different correct caches. The best modal merger gets **7,398/8,640 = 85.625%**. The simple three-way heuristic from paper 09 gets 5,817/8,640 (67.33%).
* Probe pair: 2,000 different observed pairs, each with one joint answer. Under ideal local computation the union rule gets **8,640/8,640**. Of the 16 possible single job behaviors, only `124` distinguishes every path behavior on its own.
* Two probes if the identity is unavailable: keep `127` and add either `164` or `524`. For instance, with `127`, outputs 0–3 identify the area set directly. Output 7 means shared was present. In that case, the low two bits of `164`'s output recover the web and API flags. This takes an additional read, even if the written answers are short.

More generally, with independent inputs `x,z` and deterministic target `F(x,z)`, two values of `x` can share an exact one-way message only if they give the same `F` for **every** possible `z`. The other side cannot distinguish those values on a fixed `z`. The symmetric condition holds for `z`. Conversely, identifying the two equivalence classes suffices. In this example the identity job rule distinguishes all 125 path behaviors, and the default path rule distinguishes all 16 job behaviors. A theoretical fixed-length, per-side code would need 7 and 4 bits respectively. That is not a token count or a practical model interface.

## Fresh blind follow-up

I froze the source and prompt hashes, seed, single-try policy and scoring before calling the readers. This is a fresh draw of **24** variants of the same synthetic application, now described by short English change specifications. Every split task was actually split. The two watch-reader draft prompts differ only in the stand-in job configuration (2,726 vs 2,722 prompt tokens before harness overhead). The jobs-reader output was reused. No intermediate facts were requested in those arms.

| Interface | Correct configurations | Matched checks / 3,048 | Estimated USD |
|---|---:|---:|---:|
| Ordinary drafts, three-way merge | 16/24 | 2,880 | 0.124352 |
| Same drafts, optimal population lookup | 22/24 | 2,984 | 0.124352 |
| Probe drafts, union | 24/24 | 3,048 | 0.122664 |
| Explicit intermediate masks, union | 24/24 | 3,048 | 0.129560 |
| One joint prompt | 24/24 | 3,048 | 0.084216 |

All six GPT-6.3 Astra Max requests were correct on every individual assignment. The 22/24 modal result is one draw, while 85.625% is a population expectation. The modal lookup is privileged: it knows the entire generator distribution. The probe only needs the bit semantics and union rule. In the explicit comparison the two readers are asked for the affected areas and single-area job masks directly. The probe produced exactly those quantities in different slots.

The six requests together cost an estimated **$0.409696**, including reasoning, with no reported retries or hits. Rows reuse calls. Prices use [OpenAI standard short rates](https://developers.openai.com/api/docs/pricing); no cost for local enumeration or grading. The joint request was 3,211 prompt tokens before harness overhead. There was no imposed length cap in this follow-up. A cap between 2,722 and 3,210 would separate these particular prompts but would not preclude shortening the joint prompt. The 127 checks are determined by seven singleton outputs, and the 24 examples were batched within each request. Neither is an independent sample of model runs.

**Practical choice:** put both pieces in one request if they fit. If they cannot meet, ask for the intermediate information directly where possible. A stand-in is useful when a reader has a fixed final-answer contract. If executable rules are already available, run the planner. This example required neither discovery of the interface by a model nor inference of a large real codebase's behavior.

For prior work on information lost during decomposition versus errors made when combining good summaries, see [Xu et al., ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/8d260043c9b1f0c0a97d0e1d5c225795-Abstract-Conference.html). [Funnel](https://github.com/Lobarr/funnel/tree/2a8f7ea51a13537b08a80afbb789b25c99a1a856) already distributes map/reduce over coding-agent inputs. [DocETL](https://github.com/ucbepic/docetl/tree/a01389b924eba0958f15a4a1601b44cd3b14c0d6) supports decomposing operations and [RLM](https://github.com/alexzhang13/rlm/tree/11bca9a755ab7ec62fde89481ca118d3046cea56) supports operating programmatically on contexts. [AALpy](https://github.com/DES-Lab/AALpy/tree/801a5bede8e848c7ef868ce8b06efa8b22213a80) is relevant when looking for observations that distinguish finite states. These are related approaches, not additional benchmark arms.

## A counterexample: 18 probes or one short message?

Now use [`semver.maxSatisfying`](https://github.com/npm/node-semver/blob/b37b033b585ad5e575afeccadb426ea41bc6cea4/ranges/max-satisfying.js). One reader has a version constraint, the other a catalog. The answer is the highest allowed version present, or null. Fix the **18 stable Rollup releases** listed by the [npm registry](https://registry.npmjs.org/rollup) from 26 November to 25 December 2026 UTC. Only the identifiers are real; ranges and availability are synthetic. This is a separate deterministic example, without model calls.

Consider the 19 lower cutoffs `>= v1`, …, `>= v18`, `> v18` in ascending version order. Give the range reader any fixed stand-in catalog. Its ordinary answer can only be the catalog maximum or null. To distinguish adjacent cutoffs `i` and `i+1`, the stand-in's maximum must be **exactly** `vi`. These cutoffs require different true answers on a real catalog topped by `vi`. Every boundary must therefore be queried, even if the merger has the whole real catalog. Eighteen fixed probes are necessary and sufficient. A probe is an answer slot; several probes could be batched in one model call.

The same task needs just **one five-bit index** if the range reader can send the cutoff itself. The other reader sends the real maximum (or empty), and the merger compares the two. Alternatively, send the maximum to the range reader first and make one dependent query. Independent dispatch, a fixed answer interface and exactness are three different requirements.

For upper cutoffs the bottleneck changes sides. The range reader can report the highest acceptable version using one full stand-in catalog. But if the real catalog can have arbitrary gaps, an independent catalog reader restricted to fixed ordinary probes must distinguish a full catalog from each of the 18 single-deletion catalogs. A probe on a full catalog can reveal only the particular deletion that removes its selected maximum. All 18 are needed. A direct 18-bit availability mask suffices, and different subsets necessarily differ on some upper cutoff. If real catalogs are restricted to prefixes, one maximum suffices instead.

**Exactness versus averages.** For lower cutoffs drawn uniformly, suppose the merger knows the catalog, and `k` stand-ins are chosen optimally before seeing either input. Each probe adds at most one boundary between possible cutoffs. Within a remaining interval of cutoffs `(a,b]`, a real maximum of rank `j` strictly inside the interval forces at least `min(j−a,b−j)` errors across the possible cutoffs. Choosing the majority attains that count. [The dynamic program](catalog.py) minimizes the weighted sum over interval partitions, then checks each answer by a separate majority lookup. [Results](catalog.json):

| Fixed probe answers | Maximum rank uniform, including empty | All 262,144 catalog subsets equally likely |
|---:|---:|---:|
| 0 | 75.07% | 89.50% |
| 1 | 87.53% | 94.76% |
| 2 | 91.69% | 97.38% |
| 4 | 95.01% | 99.35% |
| 8 | 97.23% | 99.96% |
| 18 | 100% | 100% |

The second prior puts half its mass on a catalog containing the latest version. A nearly perfect average can hide an interface that cannot express most distinctions. The code verifies 2,184 real `semver@7.8.6` calls on empty, full, singleton, prefix and single-deletion inputs. Remaining counts follow from the maximum rule, not from an execution trace. In a real package manager, parse the constraint and call the resolver.

## Reproduce

Run from here, with `../research-exposure/holdout/experiment.py` at the revision checked by `probes.py`. The audit only requires `uv` and downloads the integrity-pinned npm package. Use a fresh temporary directory **outside** the supplement.

```sh
work=$(mktemp -d)
uv run --no-project probes.py audit "$work"
uv run --no-project catalog.py "$work"
```

To repeat the hosted test, keep the included `protocol.json`. `live` checks it and uses an already configured OpenCode CLI. It makes six fresh requests and refuses a second launch in a used directory. `score` runs the pinned planner, verifies the exhaustive audit and writes `pilot.json`. `prepare` was the one-time freeze used to create the supplied protocol.

```sh
uv run --no-project probes.py live "$work"
uv run --no-project probes.py score "$work"
```

Only the frozen protocol, counts, model usage and analysis code are distributed. Hosted answers and durations may vary.
