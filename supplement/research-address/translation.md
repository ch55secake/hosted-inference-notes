# Translate a selection from an unmodified OpenHands view

[translate_view.py](translate_view.py) is a read-only host adapter for the
pinned OpenHands 1.73.1 numbered text renderer. It preserves the original
model prompt. When the reader copies the displayed number, the host can
translate it to the original file position. Use it only for a typed action
that selects a row of **one specified view**.

The caller needs the complete normalized source range that the legacy
formatter used, including the omitted middle. Keep it in the same trusted
snapshot as the display. The caller also binds the selected view to a
specific request identifier, path and revision. A model answer supplies
only a positive integer. The interface does not read files or perform edits.

```python
from translate_view import bind

# These values come from the authorized editor request and its snapshot.
binding = dict(path=path, revision=revision_id, request=view_id)
view = bind(editor_text, snippet=normalized_range,
            start_line=first_source_line, **binding)

# Route the answer to this exact view. Check the current revision as well.
source_line = view.resolve(selected_number, path=current_path,
                           revision=current_revision, request=pending_view_id)
```

The adapter compares the supplied display with the exact numbered text
the old renderer would produce. It rejects unexpected formatting, a
different revision or request, an address outside the view, the joined
row and values of the wrong type. A trusted client must establish snapshot
identity. Comparing a clipped display alone cannot validate the hidden
middle. A later edit must recheck the same revision atomically.

Do not apply this conversion to a traceback, an independently known line
number, an answer inferred from another file view, a display edited in
transit, or a display already using the corrected renderer. When a value
falls inside the displayed range, an already correct absolute address can
be indistinguishable from a label. Reject an uncertain binding. For a
general editor with many concurrent sources of line numbers, prefer the
[formatter correction](openhands-line-addresses.patch).

## Checks

Run `python3 -B test_translate.py` for the pure checks. They include 252
different middle strings of the same length with zero through 251 omitted
line breaks. All display the same bytes. A single displayed label requires
252 different absolute answers across those inputs.

For the additional SDK trial use the unmodified checkout and archive data
from the [reconstruction guide](README.md). The public editor reads and
inserts markers only on temporary copies. The archived paths supply display
strings. Every returned label outside the join is converted before the host
checks the independent address and issues an insertion at the chosen row.

```sh
"$SPY" full_sdk.py translate "$DATA/base" "$SURVEY" "$DATA/translated.json"
cmp "$DATA/translated.json" sdk-translated.json
```
