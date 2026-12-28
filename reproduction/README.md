# Reproduction tools

The main library keeps each article in [PDF](../pdf/). This directory restores selected offline analyses, numerical inputs, small tools and generated test cases. Each explorer is a standalone HTML page. Open the downloaded file in a browser. Keep the directory layout to use the paper and data links.

| Studies | Material here | Interactive view |
| --- | --- | --- |
| Earlier studies through 44 | [Row addresses, location hints and stream counters](earlier/README.md) | [Full historical supplement](https://github.com/ch55secake/hosted-inference-notes/tree/93fb6ffa2924501d3a2c99cf6a277e577c03bde6/supplement) |
| 45–50 | [OpenCode repair analyses and naming controls](opencode/README.md) | [Repair comparisons](opencode/explore.html) |
| 51–64 | [Engineering sessions, timing, verification and edit reconstruction](engineering/README.md) | [Engineering sessions](engineering/explore.html) |
| 65–75 | [File versions, actions, input forecasts and timing bounds](agent-actions/README.md) | [Agent actions](agent-actions/explore.html) |

## Running the offline suite

From the repository root use Python 3.11 or later with assertions enabled. No packages are needed for these commands.

```sh
python3 -ISB reproduction/verify.py
python3 -ISB reproduction/agent-actions/verify.py
```

Both commands check file digests, numeric agreement and functional behavior. The first covers the selected earlier tools and ledgers through 64. The second includes the public edit reconstruction, exhaustive alignment tests and the timing algorithms. Pass `--node node` to either command for the optional JavaScript cases. See the [latest guide](agent-actions/README.md) for additional Git, tokenizer, compression and browser checks. The separate inventories cover the earlier distribution and the new one. Neither default program launches a coding client, uses provider credentials or sends data to a service.

These are research tools. Some accept source text on standard input and can return excerpts or proposed edits. Run only on material you are allowed to inspect. The controls use generated data. Some numerical tables summarize earlier experiments and public submissions. Recomputing a summary is a different test from repeating the original inference. No personal transcripts, account databases or live inference launchers are included.

Codex assisted with research, analysis and writing.
