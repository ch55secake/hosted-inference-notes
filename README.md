# Hosted Inference Notes

**Boxing Day edition · 26 December 2026 · 14 working papers**

[Read the collection (PDF)](pdf/hosted-inference-notes.pdf) · [Experiments and data](supplement/README.md) · [LaTeX sources](src/)

When does the next request buy a better result? These studies follow the
question from the first cache write to a patch that passes its tests.
They use hosted and local language models, public experimental records
and controlled examples. Each paper includes its own methods and references.

**For offline reading**, download the collected PDF above. Its bookmarks
and internal links work offline. The [earlier ZIP](https://github.com/ch55secake/hosted-inference-notes/releases/download/latex-2026/boxing-day-2026.zip)
contains papers 01–07. The build below creates the ZIP for this edition.

## In progress

A [second reader](supplement/research-address/replication.md) will take
the [paper 14](pdf/14-addresses.pdf) debugger exercise on the same files.
The first reader wrapped all 288 replies in Markdown. We are keeping both
the strict and the fence-tolerant scores.

[Where should the next repair attempt start?](supplement/research-splice/protocol.md)
The follow-up compares bounded changes to a rejected program with a second
model request. It includes 412 Python submissions on 154 RunBugRun problems
and a separate transfer check on the 164 HumanEvalFix functions. The
[enrollment record](supplement/research-splice/membership.json) fixes the
samples and input digests before grading. The
[independent counter](supplement/research-splice/verify.py) reproduces
the pilot from the numeric records. The [controller](supplement/research-splice/controller.md)
uses only the visible checks to decide whether to retry. The
[first decisions and retry choices](supplement/research-splice/choices.json)
and the [shorter search](supplement/research-splice/deadline.md) are fixed
for all 576 starts before scoring against the reserved tests.

[Selecting a row on a real issue](supplement/research-handles/protocol.md).
On 144 different repositories the next study asks which visible row
a reference patch changed. Simple text retrieval finds one on 22 issues.
The [four displays](supplement/research-handles/README.md) have identical
source content. Changing the label alphabet reduces the two local
models’ input totals from 771,386 to 654,511 tokens each. The experiment
checks how much of this survives when we charge per correct selection.
In an [archive replay](supplement/research-handles/archive/README.md)
a rule that charges for a short explanation saved 10.89% of Qwen view
tokens and 0.21% on o200k_base against compact absolute line numbers.
This requires a host that knows the exact view behind each selection.

[Five edit locations from one token](supplement/research-ranking/README.md).
When a tool exposes first-token scores, we can rank multiple labels
without asking the model to write a list. We will compare both approaches
on 201 issues, including 57 additional repositories. A lexical shortlist
reduces the median view from 373 nonblank rows to 54. The [zero-call search](supplement/research-ranking/coverage.json) hits
70 issues with five guesses. The short view loses all visible targets
on 57 issues, which count as misses.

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

## Decisions for a coding agent

- **Can the next tool use this address?** In [14](pdf/14-addresses.pdf),
  counting omitted line breaks raised correctly placed insertions from
  96 to 192 out of 192 on a balanced set of head and tail probes. The
  [OpenHands patch](supplement/research-address/openhands-line-addresses.patch)
  fixes the address. With a selection bound to one immutable view, the
  [host translator](supplement/research-address/translation.md) also
  placed all 1,347 deliberately displaced probes using an unchanged
  editor. The [adapter](supplement/research-address/codec.md)
  removes padding while preserving every code character. Across 62,632
  historical views, unpadding saved 8,115,492 tokens on each of two
  tokenizers. [Regenerating the original views](supplement/research-toolrounds/README.md)
  recovered every byte.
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

## Build

Run from the repository root with [uv](https://docs.astral.sh/uv/) and
TeX Live. The build uses `latexmk`, pdfLaTeX, the AMS packages,
`booktabs`, `hyperref`, TikZ/pgfplots, `microtype`, Latin Modern and
CM-Super. The checked-in PDFs were built with TeX Live 2025.

```sh
uv run --no-project build.py      # PDFs, combined PDF and dist/boxing-day-2026.zip
uv run --no-project build.py 06   # just one standalone paper
uv run --no-project verify_volume.py  # audit the complete collection
```

`build.py` pins PyMuPDF inline. Once cached, add `--offline` before the
script name. Each numbered manuscript in `src/` is self-contained.
A full build checks for consecutive numbering, sets fixed timestamps and
derives each PDF identifier from its LaTeX source. It writes standalone
papers to `pdf/`, binds them with bookmarks and links into
`pdf/hosted-inference-notes.pdf` and packs all PDFs at the top level of
the ignored `dist/boxing-day-2026.zip`. Passing one or more paper numbers
rebuilds only those standalone PDFs. Building the papers never calls a model.

[The offline audit](verify_volume.py) compares each standalone page with
its counterpart in the collection, including the rendered page, text,
bookmarks and link destinations. It also checks font embedding, README
links to the papers and the contents of the local ZIP when present.
