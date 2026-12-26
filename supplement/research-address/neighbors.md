# Can a second read catch a misplaced edit?

This is an exploratory follow-up to [paper 14](../../pdf/14-addresses.pdf).
We already know that 10,212 wrong addresses on the evaluation split
return the same line text. The question is how often a literal comparison
of the surrounding lines would still fail to catch the mistake.

Use the same 1,351 pinned reconstructed views. For every original label
on a complete displaced tail line, take the intended source line and the
one reached with the printed number. Compare their text with no change
to spaces or indentation. Then take one, two, five, ten or twenty
neighboring lines **on each side**. Keep only centers whose entire
window was visible in the continuous tail. Exclude the joined fragments.
A window agrees only if every corresponding line of the underlying
normalized file matches. Compare nonblank centers separately and count
the longest contiguous matching passage. Give the number of eligible
centers and distinct views affected at each width. Also count views
whose entire complete tail agrees with the misplaced one.

A precise content comparison requires an immutable file, excludes
printed numbers, and uses the same LF line convention as the SDK.
This is a deterministic test of the bytes available at the two
positions. It makes no assumptions about an agent performing that
reread or the SDK formatting a second large range. Windows overlap
and counts are descriptive. No source is executed.

The [compact ledger](neighbors.jsonl) uses a symbol for each displaced
tail line in source order. Its low bit is one for a nonblank intended
line. Its high bit records equality with the line at the original
label. Each record gives the source snapshot identifier, the one-based
printed number of the first displaced row, the number of hidden LF
separators, and the symbols. A record with no displaced rows has
an empty string. Two independent counting routines verify the window
totals. No file contents are distributed.

```sh
python3 -B test_neighbors.py
python3 -B neighbors.py | cmp - neighbors.json
```

To repeat using the raw files, complete the [snapshot reconstruction](../research-toolrounds/README.md)
and use a fresh output file. Existing files are never overwritten.

```sh
python3 -B neighbors.py --source "$DATA" --write "$DATA/rebuilt.jsonl" | cmp - neighbors.json
cmp "$DATA/rebuilt.jsonl" neighbors.jsonl
```

## Findings on the reconstructed views

The [counts](neighbors.json) distinguish all rows from nonblank centers.
The one-line check misses 10,212 mistakes. Of those, 9,274 have blank
centers and 938 have nonblank centers. Windows with three lines miss
167, five lines miss 32, and eleven lines miss two. No 21-line check
misses an eligible error in this sample. The denominator shrinks as a
window gets wider. There is no generally sufficient width. The
[constructed example](test_neighbors.py) arranges for every visible
row in a repeated tail to agree at the wrong address.

The longest observed identical run is twelve lines in
[conductr-cli](https://github.com/typesafehub/conductr-cli/blob/2df68846f22c4ab568e7430d19920617e52d0d62/conductr_cli/sandbox_features.py#L546-L557).
We selected this example after seeing the counts. We checked it with
[the actual SDK](neighborhood_sdk.py), using temporary files for the
read and insertion. An insertion at the first of the two middle lines
should go after line 551. The original SDK inserted it 294 lines early.

| Implementation | Labels shown | Lines reread | Matching lines | Inserted after |
| --- | --- | --- | ---: | ---: |
| [Original](range-before.json) | 252–263 | 252–263 | 12 | 257 |
| [Patched](range-after.json) | 546–557 | 546–557 | 12 | 551 |
| [Host translation](range-translate.json) | 252–263 | 546–557 | 12 | 551 |

Use the two pinned SDK copies and the survey data from the
[SDK guide](README.md). The target is chosen from the archived counts.
The checker asserts agreement of the entire reread and compares the
complete line list after insertion with the intended result.

```sh
set -e
for mode in before after translate
do
    checkout="$DATA/base"
    if [ "$mode" = after ]; then checkout="$SDK"; fi
    "$SPY" -B neighborhood_sdk.py "$mode" "$checkout" "$SURVEY" | cmp - "range-$mode.json"
done
```
