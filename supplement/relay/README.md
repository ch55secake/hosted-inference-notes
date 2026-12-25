# Paired construction runs · paper 04

The [checkpoint aggregates](branches.json) adapt the RQ3 data released
by Lyu, Yin and Zhang for [*When Are Parallel Subagents Effective for Coding?*](https://arxiv.org/abs/2611.33893)
([v56 supplement](https://huggingface.co/datasets/cogito233/subagent-study-data/tree/ec9bc182dbd5b2b6e0974082a76b33934dd1756d),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The study
authors ran the agents and tests. Changes here: alignment by checkpoint,
comparison of verdict sets, regrouping by test family and repricing.

For a fresh reconstruction, set `DATA` to an empty directory outside
this checkout. Download the [pinned supplement](https://huggingface.co/datasets/cogito233/subagent-study-data/resolve/ec9bc182dbd5b2b6e0974082a76b33934dd1756d/subagent_study_v56_supplement.tar.zst)
there. Run from `supplement/` with a `tar` supporting Zstandard and
wildcard selection.

```sh
tar -xf "$DATA/subagent_study_v56_supplement.tar.zst" -C "$DATA" 'subagent_study_v56_supplement/scores/programbench-codex/*/gpt-6.1-sol/*'
tasks=https://raw.githubusercontent.com/programbench/programbench/4e8456b721657898378fb2dd532813460fcc4190/src/programbench/data/tasks
curl -fsSL "$tasks/dandavison__delta.acd758f/tests.json" -o "$DATA/delta.json"
curl -fsSL "$tasks/parcel-bundler__lightningcss.aa2ed1e/tests.json" -o "$DATA/lcss.json"
curl -fsSL "$tasks/paradigmxyz__solar.5190d0e/tests.json" -o "$DATA/solar.json"
python3 -B relay/branches.py "$DATA"
```

The [analysis](branches.py) resolves duplicate checkpoints, excludes
ignored tests, requires every occurrence of the same test to pass and
checks each total against the recorded `n_passed`. It reads the records
without executing candidates. `prices.json` is a separate aggregate
history replay, not the bill for these three programs.
