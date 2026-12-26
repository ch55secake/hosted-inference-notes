# Selecting a row by a view-local label

This follow-up plan was fixed locally on 26 December 2026 UTC before
running any new labeling rule on the test split. The same fixed test
histories supplied the earlier study's padding results. Their sizes,
formatting and absolute-label token totals are already known. This is
an exploratory extension on reused data with a prospective scoring
rule. The separate live experiment has its own design.

## Scope

Consider a single-view reader whose only output is one or more labels
of rows in the given display. The trusted caller already owns the exact
file revision, the immutable display identifier, the selected encoding
and the correspondence of visible rows to source locations. These are
typed arguments outside the model's answer. Require exact,
case-sensitive label lookup within this view. Reject an absent or
stale view, a revision mismatch, a malformed label, an omitted or
partial source row, an unknown label or a wrong answer type. In
particular, local decimal "12" has no implicit meaning as absolute
line 12. A response given the wrong view cannot in general be repaired
from the label alone. Supplying or checking this context is a
precondition to use.

Only a display's serialized size is at issue here. The archive cannot
supply a revision at every instant or certify a displayed final empty
row or clipped fragment as addressable. Keep every historical payload
and label position in the size comparison, including warnings and blank
rows. Do not infer action safety, edit correctness, reader accuracy,
actual latency, task outcomes or a reduction in model calls. No archived
program, model template or command is executed.

## Population and encodings

Use the prior study's frozen development and test splits. Reuse its
view predicate verbatim by calling the paired read and reversible
unpadding checks. The development split has 21,951 eligible views
(1,388,071 rows). No development view exceeds 1,413 rows. In the
4,701 test histories, expect 62,632 eligible views (4,058,122 rows)
and eight excluded responses left unchanged. Retain every other message,
the exact path header, LF, tabs, and all text after the first tab.
The input is the unpadded version of each historical response.

1. Absolute decimal digits as displayed are the primary control.
2. Local decimal digits run from 1 through the number of visible rows.
3. Spreadsheet columns run through A, B, ..., Z, AA, AB, ... in bijective
   base 26.
4. Dictionary entries are taken in order from labels.txt, SHA-256
   89af82cc991f4991afa511b598f9fe71d86cedaaa5155a862552fc8f2d8b8d8d.
   Check the 1,447 entries are distinct and individually one token on
   both encoders. For a longer response retain the entire compact
   absolute version, without a local-label note. Count all fallbacks.

Each transformed response gets a nonempty label for every display row.
Prove round-trip equality to the compact response using only the
chosen encoding, source start, row sequence and the same framing. Test
that the display mapping stays one-to-one. The dictionary lives in the
caller, with no prompt copy.

## Measures

Count the complete Qwen3-Coder wrapped tool message for each encoding,
also o200k_base of the identical strings as ordinary text. Re-tokenize
responses rather than assuming that the length of isolated labels
determines their marginal cost. The primary contrast is dictionary vs
compact absolute under each encoder. Report all four totals, pairwise
differences, counts of increased, equal and reduced responses, the
number of characters, and whether the isolated-label arithmetic predicts
the observed differences. Include the spreadsheet and local-decimal
controls even if they perform better.

For each local method also insert exactly the sentence pair below,
plus one LF, directly after the header and before the labels. Report
both a note on every transformed response and a note just on the first
transformed response per issue. Compare each to the unmodified compact
absolute baseline. Keep original requests and outputs fixed.

    Labels identify rows in this view only. Copy a label to select its row.

Reconstruct all historical Qwen prompts from first delivery as in
the prior study. Price fresh input at 1, cached prefix at 0.1 and
output at 4, and separately price all input at 1. Retain all
assistant turns. Report largest-input threshold crossings at 8,192,
16,384, 32,768, 65,536 and 131,072 tokens without decoding reserve.
Use paired repository percentile intervals from 10,000 resamples
with replacement, seed 261226, for dictionary-vs-absolute savings
in wrapped tokens on both encoders and in the warm Qwen scenario.
Sum counts within each resample. Report empty and clipped counts
separately. Any additional analyses are exploratory.

A frozen history with local labels does not by itself give a useful
agent. Later recorded arguments and user expectations can depend on
absolute locations and the original formatting. Pricing a frozen
transcript only describes where these messages occupy input tokens.
If routing, version checks, label maps or the dictionary must be
transmitted to the model, their cost needs a different calculation.
