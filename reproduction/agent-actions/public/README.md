# Public comparisons

## Edit placement

[changes.json.gz](changes.json.gz) stores 119 screened public changes from the earlier placement study. Row equality labels are local to a file. The file contains the old label sequence, disjoint edits, blank-row information, numerical grouping fields and the split. [pending.py](../lineage/pending.py) authenticates this file before decoding it. These labels preserve matching and blankness. They cannot reproduce Git's byte-level heuristics in general. Paper 66 reports separate controls on actual and symbolic bytes.

## Numerical replay

[numeric.py](numeric.py) accepts one normalized main episode per JSON line. It recomputes the direct and adjusted comparison in paper 74 and both duration analyses in paper 75. The separate calibration comparison has its own code in [scale.py](../grouping/scale.py). No downloader or account is required for the [artificial example](example.jsonl).

```sh
python3 -ISB public/numeric.py < public/example.jsonl
python3 -ISB public/test_numeric.py
```

Each line is an array `[family, task_number, common_task, rows]`. Use a nonnegative integer stable across all attempts of a task. `common_task` is true only for the separate complete-task panel. The family names used by the comparison are `sonnet_56`, `opus_56` and `astra_63`. Each row is an ordered array of 12 fields.

| Index | Field | Convention |
| ---: | --- | --- |
| 0 | Event time | Integer milliseconds since the first main event. Use zero throughout for Codex. |
| 1 | Prompt | Reported total prompt, including cache reads and writes |
| 2 | Read | Cache read count. Substitute zero only for a missing Codex read and clear field 10. |
| 3 | Output | Reported completion count, used once |
| 4 | Tools | Number of calls in this main decision |
| 5 | Searches | Calls named `grep` or `Grep` |
| 6 | Result bytes | Sum of UTF-8 lengths of the linked scalar strings |
| 7 | Result units | Sum of separate ordinary `o200k_base` lengths for those strings |
| 8 | Scalar | Boolean. Every tool result is a linked scalar string. |
| 9 | Contiguous | Boolean. The preceding main decision ends at the raw step immediately before this one. False for the first row. |
| 10 | Read known | Boolean. The read count was present. |
| 11 | Write | Recorded write count. The duration calculation requires only five-minute writes. |

The file represents a previously screened cohort. This program does not perform identity screening. Use only the pinned public submissions in the articles for reproduction. Group main calls as described in paper 53 and match results by the original call identifier before discarding the text. For Claude Code the scalar is the content of the original tool result in the metadata. For Codex it is the linked observation's content. Confirm that all Claude writes are five-minute writes and that the separately reported read agrees. Subtract the first event time after rounding each timestamp to milliseconds. Setting a missing read to zero assigns the entire prompt to the measured amount beyond reads. The reported articles disclose the affected observations.

Run `python3 -ISB public/numeric.py --check < screened.jsonl` only with a complete, independently prepared comparison. It checks every pooled cell, including task sensitivities and timing bounds, against [public-alert.json](../aggregate/public-alert.json), [retention.json](../aggregate/retention.json) and [change-field.json](../aggregate/change-field.json). During preparation the numeric route matched these three complete files on the screened public records. No normalized episode or archived trace from those jobs is shipped here. The small example is deliberately invented.

Use compact UTF-8 JSON with fewer than 4 MiB per line and 1–4,096 rows per episode. This analysis expects trusted, well-formed episodes with positive comparison denominators. Use `--check` for the recorded benchmark or omit it to print pooled data from another compatible sample.
