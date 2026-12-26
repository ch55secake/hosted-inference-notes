# Compact numbered editor views

[codec.py](codec.py) requires only Python 3.10+. Use it only on successful,
bare, numbered text-file views from the [patched editor](openhands-line-addresses.patch)
before serialization. Never parse transcripts or model replies this way.

```python
from codec import compact, expand

# obs is the trusted editor observation.
if obs.command != "view" or obs.is_error:
    raise ValueError("expected a successful view")
first = view_range[0] if view_range else 1
packed = compact(obs.text, path=obs.path, start_line=first)
assert expand(packed, path=obs.path, start_line=first) == obs.text
```

Only left padding on line numbers and the `...` join marker disappears.
The header, tab, indentation and notice survive. For saved UTF-8 views use
`path.read_bytes().decode("utf-8")`. Expansion restores the display exactly.
The editor already normalizes line endings, omits hidden source and appends
a display LF even when the last source line lacks one.

On `ValueError`, leave the observation untouched. A numbered clipping notice
at the cut can also be literal file content. Both functions reject this
ambiguity unless you confirm an uncut range with `clipped=False`. Use
`clipped=True` to require a join. Verify the snapshot before using addresses.

## Check the second limit before sending

The editor clips at 16,000 source characters **before** adding labels.
The pinned SDK's [tool serializer](https://github.com/OpenHands/software-agent-sdk/blob/72acd635ccd02dbec55b1f03aedc106754f13646/openhands-sdk/openhands/sdk/llm/message.py#L493-L501)
also clips when `len(text) > 50_000`. Count the header and wrappers. The
string serializer joins blocks with LF. List and Responses serializers check
each block. If over budget, request smaller ranges on the same snapshot with
their original starting addresses. Verify serialized text equality.

For `/workspace/module.py`, `"π\n" * 7292` gives 65,691 padded characters.
Exactly 50,000 compact characters (57,292 UTF-8 bytes) survive all three
serializers. Prepending one `π` makes 50,001, which gets cut to 50,000.
The returned length alone cannot detect loss. Ranges 1–3,646 and 3,647–7,292
recover the complete display in this example. This synthetic check is separate
from [live.py](live.py), which sends a user message directly.

## Replay

Run `python3 -B test_codec.py -v` here for standalone cases. Optional checks
use the render and fetch output directories and the pinned, patched SDK's
Python environment. They make no model calls.

```sh
OPENHANDS_AFTER="$RENDERS/after" OPENHANDS_SOURCE="$INPUTS/source" \
  python3 -B test_codec.py -v
OPENHANDS_SERIALIZER=1 "$SDK/.venv/bin/python" -B test_codec.py -v
```

The 96 views round-trip exactly, saving 137,723 of 1,844,423 UTF-8 bytes.
The snapshot check verifies all 22,221 head and 20,866 tail addresses.
The 96 joins remain unnumbered. The [OpenHands license](OpenHands-LICENSE)
covers its notice text.
