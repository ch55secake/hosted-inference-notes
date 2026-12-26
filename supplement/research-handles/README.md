# Can a coding tool use shorter labels to select a row?

[Live-study protocol](protocol.md) · [Membership](membership.json) ·
[Display positions](positions.json) · [Fixed inputs](frozen.sha256) ·
[Reproduction](reproduce.md) · [Archive measurements](archive/README.md) · [Archive protocol](archive/protocol.md)

A number, a spreadsheet column name or another short label can point to a
row when the host knows **which view issued it**. A label used this way
is local to that view. The user still needs absolute line numbers for
cross-references, tracebacks and ordinary file ranges. These experiments
test only the narrower selection task.

The two collections share source material. The historical accounting
holds future actions fixed and changes the displayed labels. The live
study asks a model to choose a row that changed in a real reference patch
on a known file. Its 144 issues come from different repositories, all
outside the earlier 96-file debugger sample. The issue and a file view
are the only task inputs for live decisions.

## The interface

[handles.py](handles.py) renders the same code under four label systems.
Bind the exact immutable view to the current selection request. Keep the
view object in trusted host state. Require an exact string label and the
same normalized source revision on return. For example, on authorized
text already available to the host,

```python
from handles import render

source = "n = 1\nprint(n)\n"
view = render("demo.py", source, "dictionary")
line = view.resolve(path="demo.py", current_source=source, label="AB")
assert line == 2
```

The path and contents alone cannot disambiguate two separate displays.
Use this interface only for a single pending selection on a known view.
A caller with several pending views needs a separate trusted view identifier.
A revision check and a subsequent write would have to be atomic. This
example has no write operation. A clipping join is never addressable.

## What the model selected

Each reader receives four versions of each issue with the same source,
path and question. A valid answer resolves to a row in that exact
view. A hit requires a visible old-side line changed in the reference
patch. BM25 on the nonblank rows found one on 22 issues. This costs
no generation.

| Labels | Input per model | 7B valid | 7B hits | 4B valid | 4B hits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Absolute decimal | 771,386 | 0 | 0 | 51 | 13 |
| Local decimal | 769,211 | 0 | 0 | 48 | 13 |
| Spreadsheet | 662,246 | 58 | 13 | 84 | 26 |
| Dictionary | 654,511 | 63 | 14 | 68 | 15 |

The [7B results](results-7.json) have no decimal selections. The paired
input-per-hit comparison to absolute numbering is therefore undefined.
The [4B results](results-4.json) use independent calls on exactly the
same issues. The article gives both times and uncertainty. The compact
dictionary cuts total input by 15.15% on both models.

An [exploratory check](recovery.md) kept valid selections and used
the highest-ranked BM25 row after a failed parse, including abstentions.
It produced [27 hits with the 7B dictionary](fallback-7.json)
and [27 with the 4B dictionary](fallback-4.json). A default
after a failed parse is still a guess. Nothing in this procedure
authorizes a write.

Spreadsheet labels doubled the second reader’s strict hits from
13 to 26 relative to absolute numbers. Under the exploratory rule
that first tried matching an unresolved identifier to a row, the
result was 41. Of 60 replies that did not resolve directly, 22
contained exactly one identifier also present in the source.
Selecting its best matching row added seven hits over the default
and lost none. This was one of several comparisons. The same change
on the 7B spreadsheet replies gained three and lost three.
The [independent tally](recount.json) reconstructs the gains and
losses from the released numeric decisions.

## Offline checks

Run these commands here with Python 3.11 or later and assertions enabled.

```sh
set -e
python3 -B -m unittest test_handles test_recover
python3 -B ../run_identity.py handles
python3 -B recount.py | cmp - recount.json
for size in 7 4
do
    python3 -B analyze.py "$size" | cmp - "results-$size.json"
    python3 -B recover.py "$size" | cmp - "fallback-$size.json"
done
```

The [model manifest](runs.json) links each launch record to a snapshot
and a released ledger. The checks use public numeric positions, digest
records and grammar-limited answers. Independent regeneration of the
prompt lengths requires the tokenizers and original inputs. The
[reproduction guide](reproduce.md) describes that separate step.
