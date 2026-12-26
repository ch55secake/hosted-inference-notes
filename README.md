# Hosted Inference Notes

**Boxing Day edition · 26 December 2026 · 13 working papers**

[Read the collection (PDF)](pdf/hosted-inference-notes.pdf) · [Experiments and data](supplement/README.md) · [LaTeX sources](src/)

When does the next request buy a better result? These studies follow the
question from the first cache write to a patch that passes its tests.
They use hosted language models, public experimental records and small
controlled examples. Each paper includes its own methods and references.

**For offline reading**, download the collected PDF above. Its bookmarks
and internal links work offline. The [earlier ZIP](https://github.com/ch55secake/hosted-inference-notes/releases/download/latex-2026/boxing-day-2026.zip)
contains papers 01–07. The build below creates the ZIP for this edition.

## In progress

[Line numbers in clipped files](supplement/research-address/README.md).
On temporary copies of 96 public Python files, a correction to the OpenHands
file editor placed all 192 insertion markers at the intended address. The
original placed 96 correctly. Each file supplied one probe on either side
of a middle cut. The [follow-up protocol](supplement/research-address/protocol.md)
tests how often a coding model selects the correct lines from those views.
The [SDK patch](supplement/research-address/openhands-line-addresses.patch)
and [compact display adapter](supplement/research-address/codec.md) are
available for local evaluation. The [archive replay](supplement/research-toolrounds/README.md)
finds that removing only the spaces before line numbers saved 8,115,492
tokens across 62,632 recorded file responses, under each of two tokenizers.
All 62,632 original responses can be reconstructed exactly.

The [first model check](supplement/research-address/README.md) found that
Qwen2.5-Coder enclosed all 288 answers in Markdown, so every strict JSON
score was zero. Allowing one fence, both addresses were correct in 0/96
original views, 14/96 corrected views and 12/96 compact corrected views.
Translating the original answers in the host got 16/96 without another
request. A [second model](supplement/research-address/replication.md)
will take the same test.

[Where should the next repair attempt start?](supplement/research-splice/protocol.md)
The follow-up compares bounded changes to a rejected program with a second
model request. It includes 412 Python submissions on 154 RunBugRun problems
and a separate transfer check on the 164 HumanEvalFix functions. The
[enrollment record](supplement/research-splice/membership.json) fixes the
samples and input digests before grading.

[Selecting a row on a real issue](supplement/research-handles/protocol.md).
On 144 different repositories the next study asks which visible row
a reference patch changed. Simple text retrieval finds one on 22 issues.
The [four displays](supplement/research-handles/README.md) have identical
source content. Changing the label alphabet reduces the two local
models’ input totals from 771,386 to 654,511 tokens each. The experiment
checks how much of this survives when we charge per correct selection.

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

## Decisions for a coding agent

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
