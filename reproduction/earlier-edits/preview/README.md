# How early is a complete patch visible?

**ch55secake** · Study 87 · 28 December 2026

[Paper](../../../pdf/87-patch-previews.pdf) · [Explore proposals](../explore.html#preview) · [Tables](../RESULTS.md) · [Sources](../EVIDENCE.md)

The first complete diff matched the selected submission in 87 of 653 assessable proposals. Only 60 of those matches left a further nonterminal call. A rule combining the most recent change per path matched 164 submissions. Only 166 supported submissions had every file section available. Extra search among the same observed sections could still help choose a cheaper candidate or act sooner.

## Offline examples

Run these from this directory with Python 3.11 or newer. The scripts use the standard library.

```sh
python3 -ISB example.py
python3 -ISB test_preview.py
```

[The example](example.py) shows why the price change in a partial diff cannot establish a result for a second file. [The tests](test_preview.py) cover 1,365 observation sequences, 2,401 snapshot sequences, invalid text and aggregate arithmetic. They do not run a shell command or evaluate code from a dataset.

## Public replay

Use the [pinned Longtail-SWE objects and Python instructions](../EVIDENCE.md#longtail-swe). They are obtained separately from Nebius. Give either script the same directory containing the two Parquet objects. The reader checks size and hash first. The following uses an existing uv and PyArrow cache.

```sh
uv run --offline --no-project --with pyarrow==22.0.0 python -IB visibility.py /path/to/parquet
uv run --offline --no-project --with pyarrow==22.0.0 python -IB audit.py /path/to/parquet
```

* [The observation reader](extract.py) consumes completed, matched and untruncated shell observations with a literal `git diff` marker. It accepts a contiguous group of ordinary text sections. Simple added and deleted file sections are supported. Quoting, renames and commands that show only part of a change can prevent recognition. A well-formed observation can still describe a subset, a stale revision or invented text. No part of this code grants execution authority.
* [The main replay](visibility.py) compares its results to [development](dev.json) and [comparison](test.json). `--fold dev` or `--fold test` prints one aggregate. Each repository stays in its study 83 partition. Membership was assessed earlier for other questions. We set the six study 87 policies on development before comparison.
* [The audit](audit.py) makes another pass with the same section reader and its own tabulation of event positions, eligibility, exact substrings, proposal counts, matched lead and the section bound. It checks every group and merged hit belongs to the supported decomposition. It uses no task evaluation code.

All results use saved grades for selected candidate patches with matching identity, redaction and task statement checks. The six comparison attempts outside the event grammar count towards all attempts with no trigger. The 68 unassessed first proposals are included in total jobs. No grade is transferred to a new edit.

| Key | Interpretation |
| --- | --- |
| `first`, `two`, `all` | Propose the first one, two or all distinct eligible groups. |
| `merged` | Maintain one current section per path, sort paths and propose each distinct concatenation up to 512 KiB. |
| `whole`, `repeat` | Require the group to fill the output, or wait for the first repetition of a group. |
| `literal` | Retrospective substring search using the submitted bytes. This rule cannot trigger online. |
| `fired`, `jobs`, `known_jobs` | Attempts with a proposal, total jobs, jobs with an assessable submission. |
| `hit`, `pass_hit`, `lead` | Matches, matches to a passing submission, matches with a further nonterminal call. |
| `extra`, `units_1`, `units_3`, `units_10` | Remaining nonterminal calls summed over matches, uncapped and then capped per match. No assistant work is removed. |

The public measurements count attempts and displayed artifacts. They cannot establish an earlier working directory, the moment a file was written, service cost or user attention.

## Local revision replay

[The host reducer](host.py) reads the [engineering schema](../EVIDENCE.md#using-your-own-records) with `message.finish` as well. Use `stop` for the recorded ordinary stop. Preserve non-assistant boundaries, including `user`, `location-switched` and `compaction`. Remove content before sharing anything. The reducer needs only nonempty text indications, opaque snapshot equality within the session and the fields for tool classification. Leave paths and commands out of any published records.

```sh
python3 -ISB host.py A=/path/to/session-one.jsonl A=/path/to/session-two.jsonl
python3 -ISB host.py --wide A=/path/to/session-one.jsonl
```

Each group label denotes one project. By default any non-assistant record or successful text-only stop closes a stretch. The wide definition allows non-assistant events other than a user record, compaction or location switch. Each trigger has one notice per stretch. A new successful single native patch with known, changed endpoints can replace the pending version. Missing, different or invalid steps clear that version.

[The measured counts](host.json) separate stable observations, later changes, changes that returned, missing endpoints and interruptions. `ms` contains sums of remaining decision durations including the final response. `before` excludes that final decision. The quantiles use the lower inverse of the empirical distribution. These are opportunities to begin reviewing a tracked state. There are no records of a person accepting a preview or time actually saved.

Codex assisted with research, analysis and writing.
