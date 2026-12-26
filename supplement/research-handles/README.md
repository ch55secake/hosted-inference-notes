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

## Offline checks

With Python 3.11 or later and assertions enabled,

```sh
python3 -B test_handles.py
```

The tests include reconstruction of the address map and checks on the
precomputed input token counts. The two tokenizers used by the local
models agree on the prompt totals. Compact absolute labels take 771,386
input tokens across the 144 requests. The fixed label dictionary takes
654,511. The selected row, success rate and timing require actual model
replies and cannot be inferred from these totals.
