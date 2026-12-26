# Can the replacement predict the rest of the edit?

Internal protocol, 26 December 2026 UTC. This is an analysis plan for paper 22,
written after development exploration and before measuring these predictions on
the evaluation repositories. It has no outside registration. Earlier work on
the same archive supplies the selection, the serializer, and population totals.
The archive itself has already been studied. Only the prediction analysis here
has this prospective split.

## Population and question

Use the [SWE-rebench OpenHands selection](../research-toolrounds/inputs.py).
Within each repository and issue take the trajectory whose identifier has the
smallest SHA-256 digest. A lowercase repository name with SHA-256 starting
in 0, 1 or 2 goes to development. There are 1,605 development issues from
350 repositories and 4,701 evaluation issues from 1,473 other repositories.
Include every assistant turn and its generated tokens through the end marker
in the [static Qwen rendering](../research-toolrounds/qwen.py). Keep all
outcomes, all argument orders and all lengths. The archive gives structured
records. Neither the original wire order nor the original token IDs are
known. This question concerns that specific rendering.

The operational question is whether an already emitted replacement and prior
displays can determine the entire remaining output. The primary comparison
asks what predicting the other boundary adds when the starting position,
source and decision to draft are held fixed. We expect a positive difference
in exact suffix matches per trigger for primary versus fixed. Report the
effect regardless of sign. The primary quantity for practical scale is exact
suffix tokens divided by every generated assistant token, including all
untriggered turns and all already emitted prefixes.

## Eligibility and available information

Use [decoder.py](decoder.py) and [measure.py](measure.py) as frozen by
[protocol.sha256](protocol.sha256). The first trigger in each assistant turn
is the literal editor opening followed by a nonempty one-line path field and
a new_str field through its closing delimiter and LF. Arbitrary preceding
assistant text is allowed. A stream iterator stops at the closing token,
before seeing even the opening of the possible old_str field. Keep every
trigger, including look-alikes, unexpected subsequent fields, extra calls,
failed edits and cases without a draft. The only other information available
to the predictor is the history of this trajectory up to the preceding turn.
No archive content, command or proposed action is executed.

The primary corpus contains each earlier numbered display of that exact path
from view results or successful str_replace snippets. Require one adjacent
matching editor request and tool result with equal nonempty call ID and the
literal path-specific header. Strip consecutive, tab-delimited cat -n labels
from LF-terminated lines. Stop at the first malformed or clipped row. Search
distinct displays separately, most recent first. No filesystem or inference
about whether the display is still current. Split text literally on LF.

## One proposal per method

Let w be the replacement line count. Within one display find every interval
from a matching first line to a matching last line. For an interval of length
l, p counts equal lines going forward at the left edge and q going backward
at the right edge, against the corresponding ends of the replacement. Maximize
lexicographically min(p+q,l,w), min(p,q,l), then negative absolute deviation
from w. Prefer more recent displays, earlier starts and earlier ends. When
no pair exists, take the longest matching replacement prefix at any display
location, breaking ties by recency then earliest start. If that also fails
try the line n-gram rule below, otherwise abstain.

On the **same** displays compare the following controls.

* **Fixed** takes the primary source and start with w lines.
* **Width** selects by longest prefix and takes w lines. **Prefix** takes
  just the matching prefix. **Ends** drops both primary fallbacks.
* **N-gram** maximizes the character count of an exact linear run of lines
  starting nonblank, counting one additional character per line. Align it
  at its offset in the replacement and require a nonnegative start. Prefer
  more lines, recency, earlier source occurrence, then earlier replacement
  occurrence. Take w lines from the aligned start. All w-line rules stop at
  the display boundary if necessary.
* **Copy** uses the replacement itself even if the path has no history.
  **Syntax** drafts only the standalone old_str opening for a separate
  partial-credit comparison.

Vary the source corpus separately with the same primary policy. **Reads**
retains only view results. **Creates** adds nonempty file_text from prior
creates with an exact path-specific success acknowledgment. **Stitched**
appends contiguous runs from the latest numbered row at each line number
to the primary displays. This can splice different file versions. Keep
these three variations separate.

Form each terminal proposal by encoding the complete old_str field, the
command field set to str_replace, both closing tags and the stop token.
Abstain on an interior stop. Compare the independent proposal IDs with
every remaining token of the reconstructed turn. Check prefix and suffix
round trips separately at every trigger. Only after making the proposals
inspect the subsequent fields, direct structured arguments and next receipt.

Development had 5,003 triggers, 4,999 expected suffixes and 2,084 exact
primary predictions. The fixed control had 985, n-gram 937, reads 1,186,
creates 2,704 and stitched 2,086. We chose separate primary displays to
avoid constructing unobserved text. Development informed the search,
controls and diagnostics.

## Outcomes and accounting

Give triggers, proposals, rejections, abstentions, whole exact suffix counts
and exact suffix tokens. Also give the number of affected issues and
repositories. Record output in all turns and all triggered suffixes, fields
in the expected order, evidence of preceding displays, and the retrospective
bound for a contiguous whole-line drafter (the target occurs in a single
primary display with the specified framing). Report hits by same versus
changed line count, equal old and new values, and immediate path-specific
affirmative edit receipt. These are diagnostics, never filters. Count tokens
fully inside old_str using the byte-level token spellings, omitting any token
crossing either field boundary.

For a complete-only verifier, let H be matched suffix tokens, A attempted
blocks, D total proposed tokens, G triggers and T all output tokens. Report
(H - b A)/T at block costs b in 1, 4, 8, 16, 32 and 64 ordinary steps and
the break-even H/A. On a rejection, pay the block and regenerate the entire
remaining output. For sensitivity also use (H - 4 A - alpha D - G)/T with
alpha in 0, 0.1, 0.25 and 0.5 and give the break-even alpha. Charge the
extra step even on triggers with abstention. Repeat the complete-only
accounting with caps of 256 and 512 proposed tokens. Skip oversized drafts
using only proposal length, without truncation or consulting target length.

Separately report ideal partial credit. For a proposal with common prefix k
and remaining output n, count min(n,k+1) avoided ordinary steps before
charging the block. This assumes an available bonus prediction. Compare
against syntax alone. None of these counts measure wall time, monetary cost,
inference quality, acceptance by a live model or task success.

Use paired repository resampling. Sample as many repositories as observed,
uniformly with replacement, keeping complete trajectories and recomputing
ratios of sums. Sort repositories by the digest of their original name.
Use Python Random(261222).choices for 10,000 draws. Report marginal central
95 percent intervals using order statistics 250 and 9,750 and any undefined
draws. Include exact per trigger, per proposal and per turn, matched share
of all output, the primary minus fixed and primary minus n-gram paired
differences per trigger and in matched output share, the effect of reads
alone and of including creations, and net complete-only share at b=4.
The primary contrast is primary minus fixed per trigger. All other contrasts
and sensitivities are descriptive.
