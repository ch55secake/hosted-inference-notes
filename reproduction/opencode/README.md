# OpenCode and agent context

[Collected articles](../../pdf/opencode-repairs.pdf) · [Offline comparisons](explore.html) · [Numerical tables](data/)

Run the following commands from this directory with Python 3.11 or later.

```sh
python3 -ISB recalculate.py
python3 -ISB extensions.py
python3 -ISB profile/decisions.py profile/sample.json
python3 -ISB explorer/build.py --check
```

The first two commands check counts, task outcomes, timing and sensitivity to unusual jobs. The reader displays 108 non-pilot attempts. The additional 24 pilot attempts are in [pilot.csv](data/pilot.csv). The OpenCode 2.6.7 fixture records for [initial title requests](titles/fixed/records.jsonl) and [session continuation](retained/fixed/records.jsonl) contain request metadata and digests from generated scenarios. They support the reader's request comparison. They do not measure real billing.

[The profiler](profile/decisions.py) accepts explicit session exports or one-run streams. [The display renderer](renderer/echo_render.py), [source selector](prototype/selector.mjs), [delivery gate](pointers/gate.mjs), [guide substitution](guide/message.py) and [local title policy](local-title/policy.mjs) have offline controls in [the earlier suite](../verify.py). The optional prototype source is unregistered. No live configuration or trusted policy is distributed. Giving a known ticket title at session creation retained a descriptive title in the controlled tests. Automatic source attachment sometimes increased total repair time even when it reduced lookups.
