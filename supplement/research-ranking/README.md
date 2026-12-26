# Five edit locations from one generated token

[Protocol](protocol.md) · [Checksums](frozen.sha256) · [Prompt digests](preflight.json)
· [Hardware and time allocation](resources.md)
· [Reproduction](reproduce.md) · [Extra repositories](transfer.json) · [Decision checks](verify_ranks.py)

A tool can show a short label next to each possible edit location. At
the first step the model scores every token in its vocabulary. If all
the labels are single tokens, a caller with access to those scores can
recover five candidate locations from a single step. This approach
follows [FIRST](https://arxiv.org/abs/2406.15657) and its
[reproduction](https://arxiv.org/abs/2411.05508). The application here
is selecting lines in files that agents actually requested.

We compare this with asking the same reader to write out five labels.
The full view has a median of 373 complete nonblank rows. A second view
has a median of 54 after shortlisting by issue terms, while retaining
the same labels for each row still displayed. The patch determines
eligibility and supplies the outcome labels. Retrieval and prompt
construction use only the issue, path and source.

The [earlier 144 files](../research-handles/membership.json) and
[additional 57](transfer.json) have no shared repository, issue,
question text or source snapshot. The same independent parser verifies
every target. The four sets of prompts have identical input token counts
across the two local model snapshots. The cost comparisons depend on
the number of correct selections and cannot be inferred from these
counts alone.

| Source shown | Write a list | Score a single token |
| --- | ---: | ---: |
| Full visible rows | 950,073 | 949,470 |
| Lexical shortlist | 229,768 | 229,165 |

A [lexical control](coverage.json) hits 70 of the 201 issues with five
BM25 rows and no model calls. The 24 highest-ranked rows contain a
target on 121 issues. Adding neighbors raises the ceiling to 144.
The remaining 57 issues count as misses under either short-view policy.

Under the [time allocation](../research-draft/resources.md) only
the primary model runs on these 201 issues. We retain the preflight
for both tokenizers.

## Offline checks

Run `python3 -B test_views.py` and `python3 -B coverage.py | cmp - coverage.json` here with Python 3.11 or newer. A separate
`test_stream.py` uses synthetic tensors and the local MLX dependencies.
It exercises the two decoding paths without downloading a model.
The [preflight file](preflight.json) lists per-request input counts and
digests, all eligible addresses, the 24 lexical leaders, the reduced
addresses and the label vocabulary. It contains no prompt text.

The original [SWE-rebench data](https://huggingface.co/datasets/nebius/SWE-rebench/tree/89cdfbab4ab1bd8f5a658bb212d1b63624f4f881)
and [OpenHands trajectories](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories/tree/35455389ab51bf5e2306bfd436ef72d0f98bf882)
come from Trofimova et al. at Nebius. See
[the archive supplement](../research-toolrounds/README.md) for terms,
attribution and input reconstruction. No historical command, patch,
or program from a repository is executed.
