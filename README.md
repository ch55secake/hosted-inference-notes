# Hosted Inference Notes

**Boxing Day edition · 26 December 2026 · Seven working papers**

[Read the complete edition (PDF)](pdf/hosted-inference-notes.pdf) · [Plain ZIP](https://github.com/ch55secake/hosted-inference-notes/releases/latest/download/boxing-day-2026.zip) · [Supplement](supplement/README.md) · [Sources](src/)

When does the next request buy a better result? These studies follow the
question from the first cache write to a patch that passes its tests.
They use hosted language models, public experimental records and small
controlled examples. Each paper includes its own methods and references.

**For offline reading**, download the collected PDF or the plain ZIP
(`boxing-day-2026.zip`, containing all eight PDFs at the top level) from
Releases. The collection has clickable bookmarks and internal links; only
external references need a connection.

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

**A short route through the experiments:** read 06 and 07. The first
counts which source lines a reader can see, then checks twelve facts
in four deliberately favourable cases. The second follows actual
test outcomes. In one replay, both orders of a two-prompt policy
deliver patches on exactly the same 386 tasks. One order solves 245,
the other 262. The difference comes entirely from cases where the
caller would never ask for a retry.

## Build

Requires a TeX Live installation with `latexmk`, pdfLaTeX, `amsmath`,
`booktabs`, TikZ/pgfplots and `hyperref`, plus [uv](https://docs.astral.sh/uv/).
Run from the repository root:

```sh
uv run --no-project build.py      # PDFs, combined PDF and dist/boxing-day-2026.zip
uv run --no-project build.py 06   # just one standalone paper
```

`build.py` declares its only Python dependency (PyMuPDF) inline with PEP 723;
once cached, add `--offline` before the script name. It runs `latexmk -pdf` in
`src/` with a temporary output directory and fixed timestamps, writes the seven
standalone PDFs to `pdf/`, binds their pages into `pdf/hosted-inference-notes.pdf`
with bookmarks and working internal and external links, and packs the eight PDFs
into the ignored `dist/boxing-day-2026.zip`. Edit the numbered LaTeX manuscripts
in `src/`. The [supplement](supplement/README.md) holds the separate experiments
and their saved results.
