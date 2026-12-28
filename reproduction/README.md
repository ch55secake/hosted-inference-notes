# Reproduction tools

The main library keeps each article in [PDF](../pdf/). This directory restores selected offline analyses, numerical inputs, small tools and generated test cases. Each explorer is a standalone HTML page. Open the downloaded file in a browser. Keep the directory layout to use the paper and data links.

| Studies | Material here | Interactive view |
| --- | --- | --- |
| Earlier studies through 44 | [Row addresses, location hints and stream counters](earlier/README.md) | [Full historical supplement](https://github.com/ch55secake/hosted-inference-notes/tree/93fb6ffa2924501d3a2c99cf6a277e577c03bde6/supplement) |
| 45–50 | [OpenCode repair analyses and naming controls](opencode/README.md) | [Repair comparisons](opencode/explore.html) |
| 51–64 | [Engineering sessions, timing, verification and edit reconstruction](engineering/README.md) | [Engineering sessions](engineering/explore.html) |
| 65–78 | [File versions, actions, input forecasts and timing bounds](agent-actions/README.md) | [Agent actions](agent-actions/explore.html) |
| 79–81 | [Early repairs, conditional reads and patch placement](investigations/README.md) | [Coding investigations](investigations/explore.html) |
| 82–88 | [Early repairs, verification, patch previews and answer phases](earlier-edits/README.md) | [Earlier edits](earlier-edits/explore.html) |
| 89–99 | [Correction loops, result delivery and review timing](coding-corrections/README.md) | [Coding corrections](coding-corrections/explore.html) |

The [optional release checks](regressions/README.md) reproduce two OpenCode 2.6.7 issues and a Caelum CLI 0.1.395 completion problem. They use local scripted replies and pinned macOS clients. The offline suite checks file integrity without starting either application.

## Running the offline suite

From the repository root use Python 3.11 or later with assertions enabled. No packages are needed for these commands.

```sh
python3 -ISB reproduction/verify.py
python3 -ISB reproduction/agent-actions/verify.py
python3 -ISB reproduction/investigations/verify.py
python3 -ISB reproduction/earlier-edits/verify.py
python3 -ISB reproduction/coding-corrections/verify.py
```

Each command checks its own file inventory, calculations and functional behavior. The first covers selected studies through 64. The second includes the public edit reconstruction, exhaustive alignment tests and timing algorithms. The third recomputes the investigation tables, regenerates the interactive viewer and checks 828 symbolic placement comparisons. The fourth checks 844 verification trials, 480 compiler comparisons, 66 phase trials and 20 additional database controls. It also tests candidate matching and regenerates the earlier edits tables and viewer. The fifth checks 561 recorded client runs, a two-file read example, correction windows, power intervals, review timing and completion signals. It requires Bash, grep and sed for the small display tests. None of these default commands launches a coding client, uses credentials or sends data to a service.

Pass `--node node` to the first or second command for additional JavaScript cases. The [agent actions guide](agent-actions/README.md) covers optional Git, tokenizer, compression and browser checks. The [investigations guide](investigations/README.md) describes the five-line example and optional isolated OpenCode comparisons. The [earlier edits guide](earlier-edits/EVIDENCE.md) gives the optional source replays for Longtail-SWE and Terminal-Bench. A separate [two-file example](earlier-edits/reuse/README.md) tests incremental checking with an installed compiler. The [answer phase demonstration](earlier-edits/phase/README.md) needs only Python and illustrates how to withdraw a premature preview. The [coding corrections guide](coding-corrections/EVIDENCE.md) includes sample histories, [terminal and API controls](coding-corrections/explore.html#verdict), [two required tests](coding-corrections/explore.html#paired), [build timing](coding-corrections/explore.html#delivery) and comparisons against both public archives.

These are research tools. Some accept source text on standard input and can return excerpts or proposed edits. Run only on material you are allowed to inspect. The controls use generated data. Some numerical tables summarize earlier experiments and public submissions. Recomputing a summary is a different test from repeating the original inference. No personal transcripts, account databases or live inference launchers are included.

Codex assisted with research, analysis and writing.
