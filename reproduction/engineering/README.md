# Engineering sessions

[Collected articles](../../pdf/engineering-sessions.pdf) · [Offline comparisons](explore.html) · [Fourteen study summaries](scorecard.json)

Run the following examples from this directory with Python 3.11 or later.

```sh
python3 -ISB scorecard.py --check
python3 -ISB explorer/create.py --check
python3 -ISB clocks/inspect_export.py < clocks/example.json
python3 -ISB margins/compile_patch.py < margins/example.json
python3 -ISB receipts/check.py recover < receipts/example.json
```

* [The scorecard](scorecard.py) reconciles all fourteen summaries with the included ledgers and independent totals. The history comes from 72 previously observed sessions. The public submission counts and 123 repair attempts are separate comparisons. The [checkpoint](live/analyze.py), [verification](verify/analyze.py) and [transfer](transfer/analyze.py) scripts rescore fixed records. No historical command is executed.
* [The timing inspector](clocks/inspect_export.py) reads an explicitly supplied export. Timing from the first streamed arguments and timing from tool dispatch measure different things.
* [The ambiguity advisor](advisor/advisor.py) checks a bounded exact update on supplied text. [The compiler](margins/compile_patch.py) converts trusted positions into an exact patch. Its output can contain source. The example forces the intended occurrence by including the neighboring `group` line.
* [The receipt checker](receipts/check.py) demonstrates capture, net accounting and replay of a displayed diff with bound file versions. The matching and reversal helpers here are pure extracts from the earlier implementation. A matching display alone cannot certify the full text. [Checkpoint selection](retainer/plugin/checkpoint.mjs) and [complete lines](retainer/plugin/excerpt.mjs) are isolated selection functions with generated tests.

The [earlier suite](../verify.py) checks these examples and the numerical ledgers. The workstation inputs, private adapters, external archives and experiments that issue inference requests remain outside this directory.
