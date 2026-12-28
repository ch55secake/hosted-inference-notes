# How much time could an earlier finish save?

Use Python 3.11 or later from the parent directory. The four examples work offline. They contain invented times, tool names and harmless argument strings. The programs neither launch a tool nor open paths supplied in input. Run them on trusted local data only. The reports contain aggregate numbers and no session identifiers. Even a small aggregate can be sensitive.

```sh
python3 -ISB waits/inspect_export.py < waits/export.json
python3 -ISB waits/budget.py < waits/example.jsonl
python3 -ISB waits/phases.py < waits/phase-example.jsonl
python3 -ISB waits/changes.py < waits/change-example.jsonl
```

Time is in integer milliseconds. All examples span 20 seconds of summed decision durations. The numerical files for the last two commands describe the same schedule as the export. The budget example instead gives two calls identical finish times.

## Read a durable export

`inspect_export.py` accepts a single UTF-8 JSON object up to 128 MiB. The example shows the supported OpenCode v2 shape. A top-level `info` object and a `messages` list are required. Each assistant entry has a distinct `id`, a `content` list and ordered positive `time` values for `created`, `firstToken`, `streamed` and `completed`. Tool parts use `name`, `time` and `state`. A usable tool has a completed state and ordered creation, dispatch (`ran`) and completion inside the decision. Dispatch cannot follow stream end. Different export formats can have different clock meanings. A missing clock is never inferred from surrounding text.

The reader counts timed decisions even if a tool lacks usable clocks. Such decisions receive zero gain. It reports four overlapping selections. The broadest selects every admitted tool. Two others select shell calls or shell text containing the distinct lowercase word `watch`. The narrowest looks for a direct, foreground GitHub CLI run watch or PR checks watch with completed metadata, an integer exit and plain arguments. Its budget is one positive explicit interval or the nominal reference of [three seconds for run watch](https://cli.github.com/manual/gh_run_watch) or [ten seconds for PR checks](https://cli.github.com/manual/gh_pr_checks). See [scope.py](scope.py) for the exact lexical screen. A recognized argument does not prove the executable ran or that an interval was wasted.

`gain_by_cap_ms` gives a maximum total reduction at each common cap. `minimum_integer_ms` is the first integral cap reaching one tenth of all timed decision duration, or `null` if the target is impossible. In the example the first direct watch could finish three seconds earlier but another action limits the effect to 1.3 seconds. The background watch receives no direct-interval credit. The all-tool and shell selections each need a one-second cap to reach two seconds of total gain.

## Apply an arbitrary budget

Each line for `budget.py` is `[duration, stream_end, [[dispatch, finish, allowance], ...]]`. Use offsets from decision creation. Include every tool, assigning zero allowance to an immovable sibling. An allowance cannot exceed the service duration. A line may contain up to 128 calls. The input reader accepts less than 1 MiB per line.

The sample has a three-second maximum and requires a two-second common cap to save 10% of its clock. The expected saving is one second under independent uniform advances. If the two advances are dependent but remain uniform individually, the sharp bounds are 0.75 and 1.5 seconds. These are conditional expectations. Nothing in a clock record establishes the probability model.

## Shorten one phase or one response

Each line for `phases.py` is `[duration, first_token, stream_end, [[dispatch, finish], ...]]`. The clock begins at zero. The result gives total gains at selected percentage reductions in each duration. A target of 200,000 parts per million would require a 20% duration reduction. A constant rate that increases by 25% would shorten a fixed amount of work by that 20%.

For `changes.py` append three integers to the same list. They give all generated units including reasoning, visible units and the nonnegative cut in visible units. The cut may not exceed the visible count. A `null` call list leaves the decision in the denominator with no timing credit. This numerical diagnostic accepts nonnegative cuts only. The signed arithmetic in `Edit.effect` and `Timed.cut` also handles the compulsory JSON expansion reported in paper 77.

The `all` and `visible` multipliers are expressed in millionths. The `us` price is in microseconds per deleted unit. Each `minimum` is the first integer yielding a ten percent total time reduction. Each `_batch` variant delays launches to the end of the new stream on affected decisions. For every price, the removed duration is capped by the post-first interval of the individual decision. The examples do not change observed tool outcomes, future actions, client behavior or account usage.

## Verification

The parent [verification script](../verify.py) runs the four test programs. They include independent integration, small exhaustive schedules, integer inversions, malformed inputs and checks that a supplied sentinel never appears on the export reader's output channels. Pooled field summaries are documented in the [evidence index](../EVIDENCE.md).
