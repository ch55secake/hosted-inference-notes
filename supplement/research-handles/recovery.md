# What if the reply names a Python identifier instead of a row?

This exploratory check follows the primary 7B results. The authors have
seen its hit counts and classes of response, including the absence of
any decimal answer in either numbered condition. We have not yet matched
invalid replies to visible source rows. The 4B run is in progress. Its
answers have not been inspected. The primary protocol and scores stand.

Only offer a suggested location for review, on a known, immutable view.
Never send an inferred address to an editor. A label that resolves
directly keeps its original address. For a non-resolving reply, including
an unknown label, test whether the complete trimmed text passes Python's
`str.isidentifier`. If it does, consider every complete nonblank displayed
line with the identical case-sensitive word, bounded by nonword characters
or line ends. Comments and literal strings count as text. Rank with the
same [file-wide BM25 scores](../research-ranking/views.py) as the control.
The proposal uses no target locations.

Compare the original parser to three fixed extensions. First resolve a
word only if it occurs on exactly one visible row. Then try the lexical
leader of the file on every unsuccessful parse, including abstention.
Finally prefer the highest ranked row containing a returned word when
possible, defaulting to the lexical leader otherwise. The latter two
policies always return a row, even after an abstention. Report their
gains and losses against using the lexical leader alone. Count a hit
only on the exact marked address. Retain all 144 issues per display.

The public extension contains numeric flags and positions linked by
answer digest. Checking a word directly against the file requires the
private response and public source. A name can be a function or a
variable far from the actual edit. An invalid label remains invalid
under the main rule, even when one of these additional policies succeeds.
