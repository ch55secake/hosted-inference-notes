# Can Shell Exit Codes Tell a Coding Agent When to Retry?

Companion to working paper 34, 26 December 2026. The primary rule buys and returns a clean second solve after a nonzero status among the last three completed shell results. The choice is made before the hidden grade. The second solve receives the original task alone.

| GPT-6.3 Astra panel | Attempts | Alerts | Passes, first only | Passes, switch on alert | Seconds per success |
|---|---:|---:|---:|---:|---:|
| Zero2Repo | 150 | 18 | 80 / 300 | 80 / 300 | 3,502.39 → 3,887.94 |
| Terminal-Bench 4.1.0 | 200 | 14 | 620 / 800 | 621 / 800 | 1,354.13 → 1,489.78 |

Each panel gives equal weight to every task. The denominators enumerate all ordered pairs of distinct attempts on a task. They reuse the same attempts. Only 3 of 50 Zero2Repo tasks and 6 of 40 Terminal-Bench tasks had both passing and failing attempts. Among these, none and one respectively also varied in alerts. A switch on alert missed 6 and 31 possible gains relative to a reliable but unavailable immediate check of the first grade.

The [decision plan](protocol.md) was recorded internally at `901e09e` before tallying exit values or joining them to grades. [Transfer mapping](transfer.md) followed at `3b00ae2` after checking the shape of the 11 development tasks. This is a separate comparison on previously studied data. The task lists and all evaluated grades overlap working paper 30. The new study reads native sessions on its fixed Zero2Repo panel. Working paper 30 used the Zero2Repo index alone. The shell polling analysis in paper 31 also uses some of the same records. Prior aggregate information, including the primary panel's reliable-check count, and the initial format pilot are disclosed in the plan. Neither cohort constitutes an untouched test set.

## Offline release checks

Use Python 3.11 or newer and its standard library. Run here. No network, model, credentials or benchmark installation is required for these checks.

```sh
python3 -B verify.py
python3 -B -m unittest -q test_judge
```

The verifier checks release and protocol digests, alert/grade tables, the paired gain identities, exact conditional tails, timing identities, both blind controls, alternative windows and bound arithmetic. The tests include synthetic receipt parsing and joins, 512 three-slot policy tables and a brute-force search over all deterministic stopping and selection rules for 296 small panels. Full source counts, grouped optimization and resampling require a local replay.

## Optional local replay

Use a private directory outside version control for permitted source downloads. The Zero2Repo [release card](https://huggingface.co/datasets/Amorth710/Zero2repo_Trajectory/blob/df4217feaee3921e169986d3b462efe3d50c58d7/README.md) marks its license “other”. The [benchmark license section](https://github.com/Gradient-Data/Zero2Repo/blob/683e9a17b14631b84085685d7bfd129d09dd8e9d/README.md#license) excludes trajectories. The [public Terminal-Bench job](https://hub.harborframework.com/jobs/4b30c4e8-e97e-5c34-9e4f-05dfc27246f6) has separate [Harbor Hub terms](https://hub.harborframework.com/terms) and an [acceptable use policy](https://hub.harborframework.com/acceptable-use). This release makes no rights claim for archive content. It ships code, public case labels, digests and aggregates. Do not execute archive contents.

Keep the sibling `research-frontier/` and `research-claude-bench/` directories from working paper 30 beside this one for transfer. The optional downloads need roughly 210 MiB for trajectory objects. The first three Python commands below can use HTTPS. The last two run offline.

```sh
RAW="$(mktemp -d)"
python3 -B fetch.py "$RAW" --fetch --workers 2
python3 -B panels.py --fetch-index "$RAW"
python3 -B acquire_terminal.py "$RAW"
python3 -B evaluate.py "$RAW" "$RAW/grades.json" "$RAW"
python3 -B recount.py "$RAW" "$RAW/grades.json" "$RAW"
```

* [fetch.py](fetch.py) downloads only the three Astra native sessions on each of the [50 selected cases](cases.txt) and checks [sessions.json](sessions.json). Each entry lists the byte count and SHA-256 in attempt order. Without `--fetch`, the command checks a local cache.
* [panels.py](panels.py) checks the pinned [index](https://huggingface.co/datasets/Amorth710/Zero2repo_Trajectory/blob/df4217feaee3921e169986d3b462efe3d50c58d7/runs.jsonl) in memory before projecting case, slot, binary reward and solver microseconds on these 150 rows. Local grade projection SHA-256 is `052142ce9acadac765a64d6f1059faf5429dc7d8fcf2925a87ed6e762fd14e39`. An existing pinned `timing-selected.jsonl` from paper 30 may be passed directly in place of `grades.json`. Its Astra projection was used for this study.
* [acquire_terminal.py](acquire_terminal.py) uses the checked-in [read-only public client](../research-claude-bench/sources.py). It verifies public visibility and the expected trajectory path before downloading any missing selected trial. The panel reader checks raw SHA-256, task references, agent version, session uniqueness, header and agent-step names and agreement of three public grade fields. A populated cache requires no network. For an existing paper 30 cache, use that root as the third argument of each replay script. No development sessions are needed.
* [receipts.py](receipts.py) restricts analysis to shell call IDs, function names, fixed-position result headers and metadata. Two parsers must agree. It never interprets command arguments, reasoning, code or output bodies as evidence. Text headers may be misleading. A nonzero shell status need not indicate a failing test. Running notices do not impute the fate of a process.
* [evaluate.py](evaluate.py) reconstructs [summary.json](summary.json) and demands byte-identical results. [recount.py](recount.py) uses a second join and grouped counting, independently reconstructs the task bootstrap, exhaustively checks all subsets of first states with a possible gain and verifies [order.json](order.json).

## Reading the results

Within each panel, `count_by_fail_pass` indexes the number of nonzero exits from 0 to 3 and gives failures then successes. `alert.cells` contains rows of the form `[flagged attempts, passing attempts, flagged passes, number of tasks]`. The entry `exact` reports the favorable tail under uniform placement of passes conditional on task margins. This is an exchangeability diagnostic. Cases with no variation contribute no evidence. The primary p-value is 1.00. The descriptive transfer value is 0.80.

Policy keys `first`, `replace`, `clear` and `fewer` mean accept first, switch after every alert, switch only to a clear second attempt, and switch only to a strictly smaller count. The last three pay for every alert. `always_fewer` pays for both solves even on a clear first. `reliable` needs the hidden first grade. `blind_starts` and `blind_time` are independent blind retries calibrated to match expected starts and solver time respectively. Each has the same expected successes as first-only by symmetry. Their `fraction` stores the exact retry probability as numerator and denominator. `usec` sums recorded microseconds over the paired design. `attempts` includes all starts including failures. Solving times omit any additional verification, queue or setup costs. No dollar estimate is made.

`resampling` stores changes versus first-only. Probability changes are fractions. Time changes are seconds per returned pass. Blind probabilities are recalibrated inside each task resample. The draws use each task list's original order, seed 342026 per panel, 10,000 paired whole-task draws and sorted ranks 250 and 9,750. The Zero2Repo pass-rate interval is degenerate because no sampled task can yield a gain. It gives no population guarantee.

## Post hoc checks

* `post_hoc_ceiling` maximizes the ratio of expected returned passes to expected time. A rule can choose whether to buy using the first observation alone. Only after paying can it inspect the second observation. `count` uses just the number of final nonzero exits. `task_codes` grants task identity and the exact last three integer exit codes in order. `slot` grants hindsight identification of individual recorded attempts. The last class is deliberately infeasible in deployment. In every class the second attempt is uniformly drawn from the remaining slots. No result is selected before charging for its observation.
* `max_gains` is the most additional successful pairs at any expense. `cheapest_increment_seconds` measures the lowest added seconds per additional success, null when no gain is possible. The `best_` fields minimize overall time per returned success. Neither count nor task plus exact codes improves on first-only under this objective. A different feature, model or coupling of attempts could alter the result.
* In [order.json](order.json), each row gives retry count, returned successes and aggregate microseconds over 800 pairs for one feasible flag assignment under arbitrary within-step permutations of Terminal-Bench results. These hypothetical orders can change two alerts and reverse the sign of the small gain. The main analysis always uses stored order.
* `post_hoc_no_platform_retry` restricts the transfer to 33 tasks on which all five retained trials had zero previous platform retries. The additional success survives while time per success rises from 1,384 to 1,429 seconds.
