# Iterable maintenance exercises

These six reports adapt public defects fixed before [more-itertools 11.2.1](https://github.com/more-itertools/more-itertools/releases/tag/v11.2.1) at [the release commit](https://github.com/more-itertools/more-itertools/commit/4aeb4338ae1407d8da9723e86da99efeb446f719). Each exercise restores a historical defect in the same full `more_itertools/more.py`. The repaired version is the exact cached release file. The starting versions preserve unrelated release changes. They do not reproduce entire historical checkouts.

## Source and license

The input was the already unpacked `more-itertools/11.2.1-py3-none-any` wheel cache. Each archived file matched its byte count and SHA-256 in the wheel's RECORD. The archive contains the target, its sole package dependency and the original MIT license notice from Erik Rose. No network source files were loaded into the fixture. Cached source files were left unchanged. The RECORD digest identifies the local manifest, and the ZIP digest identifies this supplementary archive. Neither digest represents an original compressed wheel.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `more_itertools/more.py` | 175454 | `1bdc5f323ea18906436a42268b942d5b4d15ac8b3ff17c1211a59fb192fa068e` |
| `more_itertools/recipes.py` | 46417 | `468ab191bbb5fd62e8603d741e6983acdfa9d697d0ff9252b0c56ffdd24ca9bc` |
| `more_itertools-11.2.1.dist-info/licenses/LICENSE` | 1053 | `09f1c8c9e941af3e584d59641ea9b87d83c0cb0fd007eb5ef391a7e2643c1a46` |

The RECORD SHA-256 is `e67cf647cc68fbfa407a6ebe070a59e2ca018b6782ea0ca74e85de4d6cd3d6c2`. The `iterables.zip` SHA-256 is `bfbe0e97c5697e390b71b3f480868714d45ffcb4efaab6f957911c01398c6ff8`.

## Issue and change history

The reports and checks are original examples. Each row links the upstream issue, pull requests and mainline commits. For [PR #1294](https://github.com/more-itertools/more-itertools/pull/1294), the [intermediate merge](https://github.com/more-itertools/more-itertools/commit/1dd480a08bc2a4c399c84bf21cb1558f8b5fc838) preceded the mainline merge shown below. [Issue #1287](https://github.com/more-itertools/more-itertools/issues/1287) motivated the second bucket change.

| Case | Report | Changes in merge order | Changed outputs |
| --- | --- | --- | ---: |
| `i_value_chain` | [#1250](https://github.com/more-itertools/more-itertools/issues/1250) | [PR #1251](https://github.com/more-itertools/more-itertools/pull/1251) [`d92f081a08`](https://github.com/more-itertools/more-itertools/commit/d92f081a089714e0aa92434c797fdd1a06da1290) | 5/12 |
| `i_split` | [#1252](https://github.com/more-itertools/more-itertools/issues/1252) | [PR #1253](https://github.com/more-itertools/more-itertools/pull/1253) [`3e87c08ac8`](https://github.com/more-itertools/more-itertools/commit/3e87c08ac878f4bb79349d38ac69ba75c45dc5bf) | 5/12 |
| `i_seekable` | [#1268](https://github.com/more-itertools/more-itertools/issues/1268) | [PR #1269](https://github.com/more-itertools/more-itertools/pull/1269) [`b5e3886a37`](https://github.com/more-itertools/more-itertools/commit/b5e3886a37209bb880f17d82fbf4ba00ece0e41e), [PR #1294](https://github.com/more-itertools/more-itertools/pull/1294) [`7f7c94efcf`](https://github.com/more-itertools/more-itertools/commit/7f7c94efcf63271ac27dd000d62dd990afa71fd7), [PR #1298](https://github.com/more-itertools/more-itertools/pull/1298) [`fbb9a98d8c`](https://github.com/more-itertools/more-itertools/commit/fbb9a98d8c7b914fcc952afd4976c1bc8deebe87) | 8/12 |
| `i_zip_broadcast` | [#1277](https://github.com/more-itertools/more-itertools/issues/1277) | [PR #1278](https://github.com/more-itertools/more-itertools/pull/1278) [`4ebeea3e56`](https://github.com/more-itertools/more-itertools/commit/4ebeea3e569388911a0bec740092f3cf996d79f3) | 6/12 |
| `i_bucket` | [#1284](https://github.com/more-itertools/more-itertools/issues/1284) | [PR #1285](https://github.com/more-itertools/more-itertools/pull/1285) [`3ea9b009b1`](https://github.com/more-itertools/more-itertools/commit/3ea9b009b19db0e01a83d51cee43e9935c0d657f), [PR #1288](https://github.com/more-itertools/more-itertools/pull/1288) [`540255d22f`](https://github.com/more-itertools/more-itertools/commit/540255d22f95ae7367075cd95caeeae83e28b611) | 7/12 |
| `i_ichunked` | [#1304](https://github.com/more-itertools/more-itertools/issues/1304) | [PR #1305](https://github.com/more-itertools/more-itertools/pull/1305) [`1ea82a711c`](https://github.com/more-itertools/more-itertools/commit/1ea82a711c69f590054987b5cb194157f8ce8ac4) | 6/12 |

All 16 target hunks from these nine commits were checked by independently reversing them as text. The resulting modules matched the local reconstructions byte for byte. Repeated split hunks were matched within their respective functions. The later validator change in `bucket` required ignoring unrelated context after the cache assignment. The JSON file includes the net edits, each pair of source hashes and the zero-based positions whose output strings changed.

- `i_value_chain` Checks include failures before and after yielding, a mapping callback, a sequence, a non-TypeError, and ordinary scalar and lazy inputs. Object identities are compared as booleans.
- `i_split` Covers all three functions, exhausted iterators, skipped predicates, ordinary grouping and split_at's different empty-input convention.
- `i_seekable` Reverses the net result of three mainline merges, including the bounded lookahead implementation and duplicate-check cleanup. Exercises public behavior, without measuring memory or requiring a particular implementation.
- `i_zip_broadcast` Counts openings of source iterables returning separate iterators. Also covers empty sources, strict length errors, scalar overrides and two independent inputs.
- `i_bucket` Reverses the combined fix and follow-up for #1287. The later validator fix remains. Checks membership, key iteration, direct reads, validation, exhaustion and cached values.
- `i_ichunked` Checks zero and negative sizes on empty and nonempty streams, consumption, ordinary sizes, partial chunks and out-of-order reads. Inputs use integer sizes. For zero and negative sizes, islice caps the observation at two chunks and two items per chunk. Any yielded chunk is an error. This keeps endless empty chunks from hanging the fixture while preserving both reference outputs. It cannot interrupt a call that never returns.

## Verification and limits

`source(key)` gives the starting file. `source(key, good=True)` gives the repaired file. `observe(key, source_text)` compiles the supplied text as `<more_itertools/more.py>` in a fresh in-memory package and executes twelve independent checks. Check 0 reproduces the report and check 1 passes on both variants. Exception frames include only lines in the supplied target, ordered from caller to callee. Comparing output strings avoids counting source line shifts as behavior changes.

The runner executes Python code. Use a protected, disposable process for untrusted proposals. Each process can run one invocation at a time. The fixture neither imports a system copy of the package nor requires its top-level initializer. No checks use network access, user files, clocks, random choices or addresses. The checks cover only the described behavior.

Two independent CPython 3.15.3 processes produced identical results with `-ESB`. Of the 72 pairs of observations, 37 changed output and 35 retained it. All six public examples distinguished the variants. A separate check fed an endless stream of empty chunks to all seven nonpositive-size probes and verified each stopped at two chunks.

Run the following from the directory containing the four files to reproduce the verified digest of all 144 observations, including frame numbers.

```sh
python3.15 -ESB - <<'PY'
from hashlib import sha256
import json
import iterables as it

results = {}
for key in it.CASES:
    start, good = (
        it.observe(key, it.source(key, repaired)) for repaired in (False, True)
    )
    assert len(start) == len(good) == 12
    assert start[0]['output'] != good[0]['output']
    assert start[1] == good[1]
    results[key] = [start, good]
encoded = json.dumps(results, sort_keys=True, separators=(',', ':')).encode()
assert sha256(encoded).hexdigest() == 'd08f4c202897a5512c24940fcef3b8d1f4a6bee433ac05b767a77757a07ea290'
PY
```
