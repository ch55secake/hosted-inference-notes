# Which Claude Code settings change tool use?

Internal plan, 26 December 2026. Prior work in this collection measured
switching, reruns and bundles. The publisher has already reported results
and selected configurations. Two arms of the streams and output-style
panels are known from paper 39. We inspected task, setting and matching
metadata and the implementation of the arms. The component effects below
and the corresponding cells in the new files have yet to be analyzed.
This is a secondary analysis of public measurements.

## Sample

Use the [pinned HalfToken dataset](https://huggingface.co/datasets/mertdurukan/halftoken-runs/tree/bb24d8824d322d53b4e2de9e6297bc777a02b251)
and the [original bench directory](https://github.com/mertdurukan/halftoken/tree/9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e/bench).
The [design script](design.py) pins file hashes, names, configuration,
version, rounds and membership. Match the exact CLI version 2.1.358
and single model key `claude-sonnet-5-6` from both sources. Use the
[75 SWE-bench IDs](../research-expansion/eligible.txt) retained in paper 39
and the eight recent Django labels of paper 40. Require this complete
design with metadata digest
`448b63e0e1ace918dc7066b07eb9a3fca98d1ebbe9ffc641ccb56fbe2304c98a`.

| File stem | Tasks | Rounds | Configurations |
|---|---:|---:|---|
| swe-skills | 26 | 2 | slimconcise, slimskills |
| swe-concise | 8 | 10 | stock, noconcise, slimskills |
| screen-tools | 8 | 2 | stock, slim, slimconcise, slimskills, max |
| swe-streams | 75 | 1 | stock, slimskills, max |

Use only round one of streams, which includes all three arms with
matching order and a common unsharded design. Each SWE comparison
must agree on repository, shard and order. Screen has no order or shard
fields. In all four files the same issue and round must be present in
every selected arm. Cross-check published counters against the source
file, keep source hashes and compare only within files. Stop on a
discrepancy. Include failures. Never process any programs, user text,
reasoning or shell commands from these files.

There are 649 records from 223 matched blocks. Of these 310 have already
been examined in paper 39. Only 339 count toward additional coverage.
The same issues appear across files. Different rounds can be dependent.
We cannot establish randomized assignment, verify a serving checkpoint
or independently grade archived patches.


## Estimands

Each outcome is a complete session. Count calls as the sum of the
per-tool request counts. A pass requires all hidden checks. Report
CLI turns, output tokens, cache reads and writes, fresh input, total
tokens and list-price estimate as separate measures. No identification
of provider request counts or invoices. The original runner can share
one file context across a sequence of issues. Inspect its grouping and
treat conclusions conditional on that execution design.

* The primary comparison disables bundled skills while retaining the
  same restricted tool menu and Concise output style. Compare slimskills
  to slimconcise on swe-skills. Use total requested tools per full pass,
  including calls on failures. Report the absolute and relative change
  in this ratio, raw call difference per assigned run, full pass rates,
  the paired pass table, turns, total estimated cost and the contribution
  of each tool type to the call difference. Confirm the direction and
  pass change separately for each round. A lower rate with no observed
  loss requires a strict reduction in both calls and calls per full
  pass and at least as many full passes. Equal counts cannot establish
  quality equivalence.
* On the eight deliberately variable swe-concise issues, compare
  slimskills to noconcise. Both disable bundled skills and restrict
  tools. The difference is Concise output. Also compare each with stock.
  Decompose the change in raw tools into the two consecutive changes
  from stock to noconcise and then to slimskills. The path leaves one
  interaction between components unidentified.
* On the eight screen-tools Django cases compare, in sequence,
  stock to slim, slim to slimconcise and slimconcise to slimskills.
  This gives within-file checks of the two component directions.
  Use the same outcome table as above. Include the full bundle versus
  stock. Treat the separate max setup as a distinct many-setting change.
* Compare max to the regular slimskills bundle and to stock on screen
  and unsharded streams. Report slimskills versus stock on streams for
  context. Max restricts additional tools and changes memory and Git
  instructions while dropping the explicit skill switch. It does not
  identify a single switch. Report the two repositories separately
  as well as jointly for streams.


## Robustness

For the full-panel contrasts use matched resampling of issues, carrying
all rounds and settings along, 20,000 resamples from seed 2026122642
per contrast. For streams draw separately within each repository.
Use linear-interpolated percentile intervals from 2.5% to 97.5% for
changes in call rate, calls per assignment and full pass fraction.
Report denominators and undefined draws with no passes. Drop each
issue in turn. Where there is more than one shard, drop each shard
in turn using reported shard numbers within the panel. For stream
or group dependence report the available number of groups. Use a
two-sided sign count over issue-level differences in total calls,
excluding ties, as descriptive context. Do not pool source files or
treat secondary checks as extra independent primary tests.

For each contrast also compare calls on the matched blocks where
both configurations passed. Report the fraction of all paired calls
accounted for by those successes. Compare call counts on the other
blocks and examine numeric fingerprints for duplicated records.
Changing the mix of failed runs can explain a difference even if the
cost of solving a common issue does not change. Do not select a
recommended setup by merging outcomes across configurations or files.
Exploratory analyses must be marked separately.
