# Click maintenance exercises

Six independent exercises use the same [Click 8.5.1 release](https://github.com/pallets/click/releases/tag/8.5.1) and [release commit](https://github.com/pallets/click/commit/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). Each starting file reproduces one earlier defect by reversing the corresponding change in the cached release. The rest of the file stays at 8.5.1. The issue descriptions and behavioral probes were written for these exercises. They are reconstructions of upstream reports. The fixes were already public, so exposure during model training is possible.

## Cases and provenance

Each case has 12 probes. The first reproduces its issue. The second is a nearby control. The counts below compare output strings only. The links identify the actual merged changes. A blank issue ID in the metadata means the pull request itself supplied the report.

| Case and target | Upstream | Outputs changed / preserved | Coverage and adaptations |
|---|---|---:|---|
| `c_short_help` · `click/utils.py` | [PR 3865](https://github.com/pallets/click/pull/3865) · [commit](https://github.com/pallets/click/commit/70689853e39c30e36eb0d83d586cc914a74db9d3) | 9 / 3 | Restores the earlier short-help body. Uses the public command API to cover abbreviations, Unicode, first paragraphs, the no-wrap marker and length limits. |
| `c_env_hint` · `click/core.py` | [PR 3884](https://github.com/pallets/click/pull/3884) · [commit](https://github.com/pallets/click/commit/8c73ff134480f436faa0d041bd19aaf949aac22c) | 8 / 4 | Reverses both hint and help changes. Checks static names, sequences, empty declarations, automatic prefixes, aliases and visibility. |
| `c_palette` · `click/termui.py` | [PR 3677](https://github.com/pallets/click/pull/3677) · [commit](https://github.com/pallets/click/commit/8a4ce842564ae94ab050062db8525196ad476c19) | 9 / 3 | Restores the earlier color interpretation and style branches. Removes the associated version note using its revised 8.5.0 wording. Includes zero, boundaries, named and RGB colors, invalid inputs and booleans. |
| `c_usage` · `click/formatting.py` | [Issue 3360](https://github.com/pallets/click/issues/3360) · [PR 3434](https://github.com/pallets/click/pull/3434) · [commit](https://github.com/pallets/click/commit/3bb230dcd5d751f8605b46e9df5a541639d5fd4e) | 9 / 3 | Removes the branch for empty argument lists. Checks the width threshold, indentation, custom prefixes and ordinary usage with arguments. |
| `c_conversion` · `click/types.py` | [Issue 3105](https://github.com/pallets/click/issues/3105) · [PR 3211](https://github.com/pallets/click/pull/3211) · [commit](https://github.com/pallets/click/commit/fc6c7c47edd6110b6bd5a1a5297b2035214b0cd1) | 6 / 6 | Restores the old exception handler within the newer generic signature. The release added a typing-only cast to the bytes fallback. Covers empty and informative messages, a decoding fallback, unrelated errors and successful conversions. |
| `c_defaults` · `click/core.py` | [Issue 2745](https://github.com/pallets/click/issues/2745) · [PR 3364](https://github.com/pallets/click/pull/3364) · [commit](https://github.com/pallets/click/commit/c8da1fcc2cb4523c1fb5bef7f0ca82394dde1efd) | 7 / 5 | Removes the added multi-value default handling. Supplies the map directly to context construction. Checks tuple types, a custom separator, scalar and structured values, explicit input, missing values and validation errors. |

## Files and integrity

The 13 Python modules in `commands.zip` are unchanged copies from `~/.cache/uv/wheels-v6/pypi/click/8.5.1-py3-none-any`. Their bytes matched both the local distribution's `RECORD` entries and source files at the release commit. The cache supplied every executed package file. Public upstream diffs were used for review and to check the hand-entered reversals. `commands.json` records target and member SHA-256 digests, parent commits, the SHA-256 of each GitHub commit API target `patch` field as UTF-8, exact reversal intervals and verification digests. The [published wheel](https://pypi.org/project/click/8.5.1/) hash identifies the original distribution. The cache held its unpacked files.

| Item | SHA-256 |
|---|---|
| Published `click-8.5.1-py3-none-any.whl` | `8bb5376d2006950386f8c6427613334a2acadc5f559cb80e638d00b4df957e37` |
| Cached `RECORD` | `4d19ce478cef1a887cf99c9beba35969d821490553d80984efe7c276e2c4490a` |
| `commands.zip` | `8931df8fb1b514df26a7452a94b3dd7785158145a7855ed278d7a874c197564a` |
| `commands.json` | `ede8ff24406a01bd3a98f551e2044b7c7b8fee3aed9c37b20d14000a0ce0f76f` |
| `commands.py` | `752f755bc4f7b809efc07114928a03dbb6754e67c0c4e9c57844290a94b4915f` |

Click and the reconstructed changes are distributed under the BSD 3-Clause terms in `click-8.5.1.dist-info/licenses/LICENSE.txt`, copyright 2014 Pallets. Keep that notice with the sources. `click/parser.py` preserves Gregory P. Ward's and the Python Software Foundation's notices for its adaptation of `optparse`, which omits features handled by Click elsewhere. The package's text wrapper adapts standard-library wrapping to measure visible width. `licenses/CPython-LICENSE.txt` contains the installed CPython 3.15.3 license.

## Reproduction and limits

Keep `commands.py`, `commands.json` and `commands.zip` together. Import `commands` with CPython 3.15.3 on POSIX under `-ESB`. Only `CASES[key]` and `source(key)` are intended as task inputs. The other files, probes and repaired source reveal evaluation details.

```python
import commands

for key in commands.CASES:
    before = commands.observe(key, commands.source(key))
    after = commands.observe(key, commands.source(key, good=True))
    assert len(before) == len(after) == 12
    assert before[0]["output"] != after[0]["output"]
    assert before[1] == after[1]
```

Each observation loads a fresh, private in-memory package, with the supplied file compiled under its package-relative path. The 12 probes use fresh inputs in that package. The harness uses English null translations, fixed formatter widths and in-memory command contexts. It reads no application environment values, invokes no command callbacks and opens no user files. The subset omits Windows console handling, shell completion, testing helpers and interactive backends. Only approved source should be passed to `observe`, which executes Python code directly. Load failures propagate to the caller.

Every record contains a return value rendered by `repr` or the exception name and message. `frames` lists one-based target-file lines in traceback order. Use outputs for behavior comparisons. A valid repair can move lines. Each pair was exercised repeatedly in independent interpreters. All 72 repaired observations, including traceback lines, matched a direct import of the cached package. Across the six pairs, 48 outputs changed and 24 stayed the same. These probes cover the stated behaviors and do not reproduce the full upstream test suite.
