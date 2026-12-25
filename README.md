# Hosted Inference Notes

**Boxing Day edition · 26 December 2026 · Seven working papers**

[Read the complete edition (PDF, 56 pages)](pdf/hosted-inference-notes.pdf) · [Experimental supplement](supplement/README.md) · [Editable sources](src/)

[![The cover, a pair-cover construction and a break-even calculation](sample.png)](pdf/hosted-inference-notes.pdf)

When does the next request buy a better result? These studies follow the
question from the first cache write to a patch that passes its tests.
They use hosted language models, public experimental records and small
controlled examples. Each paper includes its own methods and references.

**For offline reading**, download the collected PDF, or unzip `boxing-day-2026.zip`
from Releases and open `reading-room.html`. The reading room includes all
eight PDFs and two interactive experiments. It runs directly from disk.
In the collection, tap a title on the contents page to start a paper,
or the series name in a running head to return. Only external references
need a connection.

## Contents

| PDF | Question | Pages in collection |
| --- | --- | ---: |
| [01 · Canopy: buying time with a shared prefix](pdf/01-canopy.pdf) | When should the other workers start? | 3–10 |
| [02 · The price of a second window](pdf/02-second-window.pdf) | What does it cost to put every pair of files together? | 11–18 |
| [03 · Reasoning across an expired prefix](pdf/03-expired-prefix.pdf) | Can a model switch preserve earlier reasoning after the cache expires? | 19–25 |
| [04 · What is a second trajectory worth?](pdf/04-second-trajectory.pdf) | When two branches find different fixes, which ones survive the merge? | 26–32 |
| [05 · The coverage ceiling](pdf/05-coverage-ceiling.pdf) | How can reproducing 31,692 records save less than ten cents? | 33–39 |
| [06 · One missing import](pdf/06-missing-import.pdf) | When does repeating evidence help more than reading another file? | 40–47 |
| [07 · The price of a passing patch](pdf/07-passing-patch.pdf) | If an editor can retry an empty patch, which prompt should go first? | 48–56 |

**A short route through the experiments:** read 06 and 07. The first
counts which source lines a reader can see, then checks twelve facts
in four deliberately favourable cases. The second follows actual
test outcomes. In one replay, both orders of a two-prompt policy
deliver patches on exactly the same 386 tasks. One order solves 245,
the other 262. The difference comes entirely from cases where the
caller would never ask for a retry.

## Build and proof

Run from the repository root with [uv](https://docs.astral.sh/uv/):

```sh
uv run --no-project build.py      # PDFs, reading-room.html and dist/boxing-day-2026.zip
uv run --no-project proof.py      # inspect links, text, fonts and rendered pages
uv run --no-project build.py 06   # just one standalone paper
```

The scripts declare pinned dependencies. Once cached, add `--offline`
before the script name. Typst runs without system fonts or a separate
CLI. The [shared theme](src/theme.typ) uses a 7 × 9½ inch page,
Libertinus Serif, Source Sans Pro, New Computer Modern Math and DejaVu
Sans Mono. Edit the numbered manuscripts in `src/`, then run the full
build to refresh the collection and the offline pack.

The proof script renders `proof-*.png` contact sheets and updates the
preview above. It compares each bound page with its standalone counterpart
and checks the contents, bookmarks and link destinations. It does not
contact external sites. Page breaks are deliberate; inspect the sheets
after editing. Building the papers uses the saved results. See the
[supplement](supplement/README.md) for the separate experiments.
