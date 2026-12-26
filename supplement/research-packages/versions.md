# Packaging version exercises

These six exercises reproduce historical bugs on the common [packaging 26.4 release](https://github.com/pypa/packaging/releases/tag/26.4) from 23 November 2026. Each starting file restores one earlier behavior. Every repaired file is an exact copy of its module in [release commit 19a13d0](https://github.com/pypa/packaging/commit/19a13d0652ab358ac6be3f069a7fb2f1b304ac73). The starting files retain unrelated changes from 26.4, so they are reconstructions of individual bugs.

## Cases

The last column counts changed output strings among the 12 checks per exercise. Traceback line shifts alone do not count.

| Key | First fixed | Upstream records | Scope of the reconstruction | Changed |
| --- | --- | --- | --- | ---: |
| `v_subclass_repr` | 26.1 | [PR 1090](https://github.com/pypa/packaging/pull/1090) · [commit](https://github.com/pypa/packaging/commit/d40bec383fd206a94a95c84638065987cc1450db) | Only the change to `Version` in this multi-file patch. Checks include inherited display names and escaping in custom text. | 8 |
| `v_literal_equality` | 26.1 | [Issues 766](https://github.com/pypa/packaging/issues/766) and [978](https://github.com/pypa/packaging/issues/978) · [PR 1124](https://github.com/pypa/packaging/pull/1124) · [commit](https://github.com/pypa/packaging/commit/69307a312b3e4a3d989fd46abc6cbc0acf70adba) | The input-selection change in `SpecifierSet.contains`. Newer filtering and fast paths remain intact. | 6 |
| `v_input_types` | 26.3 | [Issue 1318](https://github.com/pypa/packaging/issues/1318) · [PR 1319](https://github.com/pypa/packaging/pull/1319) · [commit](https://github.com/pypa/packaging/commit/d3e7f5d96da0c27103324cb9fb349b54e753a877) | All three error-handling changes in `Version.__init__`. Checks include invalid inputs and keyed filtering. | 8 |
| `v_replace_arguments` | 26.4 | [PR 1378](https://github.com/pypa/packaging/pull/1378) · [commit](https://github.com/pypa/packaging/commit/332d716676eb934b67ede4054a3e3e0d4022b2d3) | The complete change to `version.py`, including the previous annotations. Checks cover unknown and valid keywords, clearing fields and unchanged objects. | 5 |
| `v_specifier_inputs` | 26.4 | [PR 1485](https://github.com/pypa/packaging/pull/1485) · [commit](https://github.com/pypa/packaging/commit/9afc187996400b417b7109b1b3452d7fdcfe7696) | All six changes to `specifiers.py`. Checks cover mixed input, generators, validation and existing objects. | 9 |
| `v_literal_prerelease` | 26.4 | [PR 1511](https://github.com/pypa/packaging/pull/1511) · [commit](https://github.com/pypa/packaging/commit/cd91074b050056e2013c08611370abb4138165e7) | The old admission rule adapted to the newer `_filter_admit` helper. Its current arguments and parsed input remain. The earlier literal-combination branch and descriptions were restored, and the helper docstring was shortened. | 6 |

The issue summaries and behavioral checks were written for these exercises. Separate issue numbers appear where the upstream fix identified one. The reported examples concern public APIs. Each task supplies one full target module.

## Running the cases

Keep the four `versions.*` files together. On CPython 3.15.3, from their directory, use the following offline check.

```sh
python3.15 -ESB - <<'PY'
import versions

for key in versions.CASES:
    before = versions.observe(key, versions.source(key))
    after = versions.observe(key, versions.source(key, good=True))
    assert len(before) == len(after) == 12
    assert before[0]["output"] != after[0]["output"]
    assert before[1] == after[1]
    print(key, sum(x["output"] != y["output"] for x, y in zip(before, after)))
PY
```

`CASES` exposes the target filename and issue text. For an exercise, show the participant only that information and the starting source. The archive, metadata, checks and this note disclose the reference implementation or evaluation details.

Each `observe` call executes the supplied Python with the current process's permissions. Use reviewed source only and call it serially. A fresh in-memory package holds the supplied module and its verified siblings. The package namespace is removed afterward. The checks share one module per call and construct their inputs in memory. No installation or network access is needed.

Check 0 reproduces the report, check 1 preserves nearby behavior, and the remaining checks exercise other inputs. The result records `repr` of a returned value or the exception name and message. `frames` contains only one-based target-source traceback lines, outermost first. Python argument binding can fail before a target frame exists. Checks that cannot initialize return the same load error. Exact error messages, including keyword suggestions, can vary by Python release. Use output for behavioral comparison and frames for diagnostics.

## Provenance and verification

The five Python files and three license files in `versions.zip` came from the locally cached `packaging-26.4-py3-none-any` distribution. Each file matched its wheel RECORD length and SHA-256 digest and the corresponding file in the tagged upstream tree. Historical changes were compared with the linked public commit diffs as data. The cases execute cached source with reviewed, local reverse edits.

- Archive SHA-256 is `b635ac949be5bfee47620f56d9e7308ca30d4c342e0a912700004c281dd97624`.
- Metadata SHA-256 is `ca4250e01f35ed21cd251c5b7072acd4f21ecccae5a945efccc9018bbc00e4b1`.
- `versions.json` records each file's digest and upstream URL, both source digests per case and the reverse edits. These edits use one-based release lines and are applied from the bottom up.
- Repeated runs in forward and reverse case order across two CPython 3.15.3 processes produced identical results, including frames. All 6 reports changed and all 6 nearby controls held. In total 42 of 72 outputs changed. The checks cover the selected behaviors only.

Packaging is copyright Donald Stufft and individual contributors. The distributed upstream source and reconstructed edits are available under BSD-2-Clause or Apache-2.0. The archive retains the original `LICENSE`, `LICENSE.BSD` and `LICENSE.APACHE` in `packaging-26.4.dist-info/licenses/`. Keep those notices with redistributed material.
