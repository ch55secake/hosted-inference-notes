# Did a recorded action use a misleading row address?

26 December 2026 UTC. Internal plan before the full scans. Earlier papers
used some of these public trajectories for other measurements. Paper 14
simulated the newer renderer on matched base files and documented the
older renderer's terminal empty field. Its archive version is important.
The original run could not see a newer hypothetical display.

## Scope and what we already know

The primary archive is all 67,074 trajectories in the Nebius
SWE-rebench OpenHands release pinned by
[paper 14](../research-toolrounds/inputs.py). Use all issues and attempts,
without selecting on patch, outcome, success or length. Also report the
subset choosing the smallest trajectory-ID SHA-256 per issue as in paper
14. These are two views of the same archive. Actions are clustered within
runs and issues. Use finite census counts and bounds. We make no sampling
or independence claim and will not apply a binomial rule of three.

Check the first OpenHands and SWE-agent training shards of the pinned
Open-SWE-Traces Qwen3.8-Flash-Next medium SWE-rebench-v2 release as
structurally paired sensitivity samples. They have no receipt IDs.
Also count the clipping signatures in all eight pinned SWE-smith
training shards and the 491 examples of SWE-Gym's OpenHands SFT
success shard at revision `4aaa5a4a4b5861f4799d2336908760c190ac3b17`,
file SHA-256 `ea4bf37de020e165c5210bedddeef523d8834a89a35a8c65fec24f76f0eae4f1`.
These latter two are user-message observation formats without reliable
structured call links. Count them separately and never credit a direct
action from them. An older Nebius SWE-agent sample with a different
schema and no matching editor header in the pilot is outside the census.
Do not pool the archives.

Development looked at schema and aggregate response layouts in the
first 120 records of the previously selected Nebius development set,
each Open-SWE-Traces shard, SWE-smith training shard zero, SWE-Gym SFT
and the older SWE-agent shard. In the first two OpenHands pilots the
41 and 23 clipped messages with a numbered header had the file notice
after 16,000 characters. Earlier work knew 15,927 complete historical
whole views ended with an empty numbered field on the 4,701-issue split.
We have not checked whether later actions reused these fields.

## Observation and linkage

Scan only record fields, never run code or follow paths from calls.
Count every message, assistant turn and tool observation. In the
text-only archives the broad observation unit is a user message
immediately after an assistant. Record the numbers with the numbered
file header, generic clipping marker, exact 250- or 240-character file
notice and trailing material. The file-warning fingerprints are fixed by
[the source verification](../research-toolrounds/release.py) and the
pilot. A shell can echo text. A loose match has no provenance by itself.

For the main evidence require a single structured str_replace_editor
function call, a nonempty ID and an immediately following tool message
with matching name and ID. For the two recent shards require exactly
one tool message in this position and use the name and ID of the only
call. Require JSON object arguments, a literal nonempty single-line path
and the correct command. A view supplies only that command, path and
optionally a valid positive inclusive range or end −1. Check the exact
path in the numbered header, including standard harness wrappers where
applicable. Check every consecutive right-aligned decimal label, separator
and payload boundary. Keep tabs and blanks. Count unexpected formats,
clipped and terminal observations separately. Exposure to the next turn
requires an immediately following assistant. Presence in the transcript
cannot establish attention or full retention by the inference service.

## Endpoint 1. Observed two-sided clipping

Use the case of a text view in the SDK and tools 1.73.1 checked in
paper 14. Remove only the verified header, numbered prefixes and final
formatting LF. A matching two-sided signature needs the exact 250-character
file notice after 7,875 characters plus 7,875 characters of tail, or
7,874 when the renderer has dropped a final LF. Count separately the
cases with any complete numbered row after the marker row. An exact
older OpenHands prefix ends with that same notice after 16,000 characters.
The 240-character SWE-agent notice, generic clipping strings and tab
expansion can have other layouts. These are different strata.

Report all strict candidate exposures and the broader count of observations
containing the exact OpenHands file notice with material after it. A
matching signature alone does not certify a displacement. A possible
direct action has to explicitly name a printed post-marker label as an
endpoint or insertion address on the same path on the next turn. A
claim of actual displacement would additionally need a verified common
snapshot establishing omitted line breaks and the original location.
Never infer it by aligning duplicate strings or by using a different
revision. The count of exact exposures bounds the number of such
adjacent interactions from above. Absence of the marker from a truncated
or unlinked log does not rule out an event outside this definition.

## Endpoint 2. Whole-file addresses in the historical OpenHands editor

OpenHands 0.54.0 uses ACI 0.3.1. Its whole display numbers all fields
of LF splitting. The range validator counts lines by text iteration.
In a complete ordinary whole view with at least one source line, an
empty last field therefore prints p = N+1, where N is the real line count.
Exclude clipping markers, alternative line separators and malformed
displays. Count the corresponding exposures and issues.

Count the immediately following paired same-path range or insertion
request explicitly naming p, distinguishing starts and ends. Check whether
the receipt rejects that exact request and explicitly states the limit
N = p−1. A stricter sequence also has an immediate corrected range
using the same start, N or −1, and the exact corresponding numbered
payload from the initial view. Report sensitivity to the first later
same-path call if every intervening action is an authenticated view of
another path. Stop at a non-view, unpaired action or user intervention.
As context, count immediate same-path range endpoints around p (±2)
and the fraction of exact uses at multiples of ten. Natural rounding
can yield a matching number by chance. These are observed sequences,
without a claim of causal copying.

## Endpoint 3. The last number in a successful replacement snippet

ACI 0.3.1 passes an LF-terminated partial read directly to the same
formatter after replacement. Its terminal label p can print an empty
field even when the next source line is nonempty. Require a paired
successful str_replace on one path, exact path twice in the success
header, the standard review suffix, a complete numbered snippet with
an empty final field, and an assistant immediately after the receipt.
Count explicit uses of p in the next same-path range or insertion.
Break out incidental coverage by later rows in that immediate view,
including whole and through-end views, separately from an explicit
endpoint. Check any rejection against the stated length.

For a positive text contradiction at p require an immediate complete
same-path view, a nonblank payload at exactly p and agreement on every
other common real row. Count the subset with at least two nonblank
corroborating rows. As a stronger check, start from an earlier exact
complete whole display on that path with only view actions until this
one replacement. Require a single occurrence of the literal nonempty
search string, counting overlaps. Compute the replacement bytes from
the arguments. Require the entire predicted success receipt with the
pinned four-line context rule and the entire next view to match, checking
all addresses. Also count which such reconstructed receipts have p past
EOF or print a false empty at p regardless of a later action. A replay
match is conditional on normal text semantics and no outside writer.
It does not establish a persistent file identity or the agent's intent.

## Auditing

Use integer ledgers with no text, paths, literal identifiers, arguments,
assistant responses, source or patch content. Keep enough counts for
denominators and numeric event witnesses. Check candidate decisions via
a second parsing or reconstruction path, exercise hard cases on invented
examples and reconcile the one-trajectory sample with earlier counts.
Any additional endpoint is exploratory. Report zeros, missing scope
and mismatches rather than substituting a looser action definition.
