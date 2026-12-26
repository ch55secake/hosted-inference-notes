# Do Instructions to Batch Work Reduce Coding Agent Interactions?

[Paper 44](../../preprints/44-batching-instructions.pdf) compares
Claude Code 2.1.358 settings in 448 sessions labelled Sonnet 5.6. The
least disruptive candidate to test was the built-in **Concise** style.
It kept the same thirty advertised tools in the two full-menu panels
below. The custom style asked for several changes to how the agent
worked, including combining foreseeable actions.

| Matched comparison | Requests | CLI turns | Passes | Estimated cost change |
|---|---:|---:|---:|---:|
| Restricted menu, Concise → custom batching style | 155 → 102 | 179 → 126 | 21 → 20 of 24 | −9.4% |
| Django, stock → Concise | 295 → 230 | 335 → 270 | 35 → 35 of 40 | −15.4% |
| Three small projects, stock → Concise | 125 → 113 | 155 → 143 | 30 → 30 of 30 | −4.2% |
| Separate small project runs, stock → reduced menu, skills off and Concise | 143 → 154 | 173 → 184 | 30 → 30 of 30 | −28.9% |

The first row is the primary comparison. Requests per pass dropped
30.9%, from 7.38 to 5.10. One fewer pass disqualifies a claim of
improvement without a measured tradeoff. On the twenty pairs where
both attempts passed, requests fell from 133 to 81. The alternative
used Bash exclusively. Output tokens fell only 1.1%. The custom
configuration also enabled project settings. Its active prompt is
unknown. See the [source audit](methods.md).

The second row is a secondary comparison on eight Django issues
repeated five times each. Seven used fewer requests and one tied.
All five rounds used fewer requests, and the same 35 attempts passed.
The 22.0% drop comes from sixty-seven fewer Read, Grep and Edit
requests and two additional Bash requests. This does not establish
that the shell performed less work. The third row covers three more
tasks with ten repetitions each. All four rows count failures.

**Only one of eleven distinct task labels changed grade anywhere
in these records.** Nine always passed and one always failed. A flat
grade difference in these data therefore provides little assurance
for difficult new issues. Keep project-specific external checks.
The archive reports no actual provider request count or invoice.

## A local comparison

Claude Code's [output style guide](https://code.claude.com/docs/en/output-styles#change-your-output-style)
documents `/output-style concise`. It saves a project-level preference.
For a trial, record the existing style first and restore it afterwards.
If the previous setting was Default, use `/output-style default`.
Run the same external checks in both conditions and count every
measured attempt. This repository does not apply any setting.

[ledger.py](ledger.py) counts assistant tool-use blocks and reported CLI
turns from **one existing single-prompt CLI stream** in stream-json format.
Copy it alone or try the synthetic fixture. It uses only the Python
standard library. It makes no model requests, reads only standard input
and never executes the actions.

```sh
python3 -ISB ledger.py < example.jsonl
```

The fixture yields two requests, three turns, nine earlier and five
last-block UTF-16 units. A zero exit status means the format was
accepted. It says nothing about whether the candidate passed its tests.
No command, text, tool identifier or session ID is printed. Unrecognized
tool names fall into Other. Logs can still contain private content.
Keep them local.

The adapter expects a single system initialization with the tool list,
a session identifier shared across the assistant and result events,
and one non-error result with a positive turn count. It ignores partial
stream chunks. Like the published runner it counts repeated tool-use
blocks, separately flagging repeated IDs. It cannot detect every missing
event or identify the active system prompt. Desktop transcripts, resumed
sessions and other schemas are outside its intended use. The example
and tests are synthetic. The source release lacks raw streams to test
the adapter against these 448 summaries.

To compare settings, enter the resulting `requests` values and your
separate binary grades in the [paper 42 CSV format](../research-components/example.csv).
Use the [paired comparison tool](../research-components/README.md)
on matched attempts. Keep each issue's repetitions together and
avoid selecting only successful attempts.

## Reproduction

The [plan](protocol.md) and [design](design.py) were pinned in revision
`38fa0ea` before computing the primary comparison. Run these commands
from this directory with Python 3.13 or 3.15. Keep the sibling paper
40 and 42 data in place for the overlap check.

```sh
python3 -ESB -m unittest -q test_instructions
python3 -ESB verify.py --independent --paper ../../preprints/44-batching-instructions.tex
```

[study.py](study.py) regenerates [all fourteen comparisons](results.json)
from [measurements.jsonl](measurements.jsonl). It uses paired task
resampling, 20,000 draws per contrast. The label exchange for the main
endpoint gave 8/256 including four ties. This describes a hypothetical
exchange of whole tasks. We cannot verify the publisher's randomization.
[independent.py](independent.py) repeats the calculations with different
representations and checks denominators, rounds and tool totals.
[tables.py](tables.py) and [figure.py](figure.py) reproduce the numerical
table rows and figure from the data. [extra.py](extra.py) computes the
[exploratory grade and shell-work checks](additional.json).

The source is [Mert Durukan's HalfToken runs](https://huggingface.co/datasets/mertdurukan/halftoken-runs/tree/bb24d8824d322d53b4e2de9e6297bc777a02b251)
with the [upstream MIT notice](HALFTOKEN-LICENSE.txt). We checked
the public numeric records against the original
[seven files](https://github.com/mertdurukan/halftoken/tree/9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e/bench).
The optional commands below repeat that comparison online. They do
not download a repository checkout, execute source files or contact
a model provider.

```sh
python3 -ESB collect.py --fetch .audit
cmp measurements.jsonl .audit/measurements.jsonl
```

The `panel` field is the source filename without its extension.
Task numbers are zero-based in each suite's lexical order. Rounds
start at one. The `price` column preserves decimal cost at a scale of
10 to the 18th units per dollar. Both character fields are missing
for the 48 screen-django records. We matched 188 records to paper 40
and 32 to paper 42. The remaining 228 are new to the collection.
No repeated numeric fingerprint was found under the recorded rule.
