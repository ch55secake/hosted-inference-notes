# CPython release and changes

The [CPython 3.15.3 library](https://github.com/python/cpython/tree/v3.15.3/Lib) provides the starting files. A reverse change reintroduces a defect in the release copy. A forward change supplies a fix for the affected release. See [the Python license](../research-slices/PSF-LICENSE.txt) and the per-case notes on the exact substitutions.

| Case | Module | Report | Upstream revision | Direction |
|---|---|---:|---|---|
| [a_padding](cases_a.json) | fractions.py | [130664](https://github.com/python/cpython/issues/130664) | [c113a8e523](https://github.com/python/cpython/commit/c113a8e5236b31217d82ce289d3df6ec9e8411cd) | reverse |
| [a_year](cases_a.json) | _pydatetime.py | [152305](https://github.com/python/cpython/issues/152305) | [5733361fdd](https://github.com/python/cpython/commit/5733361fdd85519c931e67fd7cab0ff3a11b8ec0) | reverse |
| [a_iso](cases_a.json) | _pydatetime.py | [152204](https://github.com/python/cpython/issues/152204) | [e81960fb82](https://github.com/python/cpython/commit/e81960fb82977df7ace77f3c03a3b2d9a0559075) | reverse |
| [a_month](cases_a.json) | _strptime.py | [136028](https://github.com/python/cpython/issues/136028) | [731f5b8ab3](https://github.com/python/cpython/commit/731f5b8ab3970e344bfbc4ff86df767a0795f0fc) | reverse |
| [b_missing](cases_b.json) | enum.py | [132684](https://github.com/python/cpython/issues/132684) | [22bc953aa9](https://github.com/python/cpython/commit/22bc953aa9be3039629dd1315f856d2522619412) | reverse |
| [b_aliases](cases_b.json) | enum.py | [135559](https://github.com/python/cpython/issues/135559) | [26757d1351](https://github.com/python/cpython/commit/26757d135143b9e481bafd1d477634bf327910a7) | reverse |
| [b_cached](cases_b.json) | inspect.py | [131116](https://github.com/python/cpython/issues/131116) | [70748bdbea](https://github.com/python/cpython/commit/70748bdbea872a84dd8eadad9b48c73e218d2e1f) | reverse |
| [b_typename](cases_b.json) | annotationlib.py | [152692](https://github.com/python/cpython/issues/152692) | [6979003a1d](https://github.com/python/cpython/commit/6979003a1d73383ce798eb1301fe93d4d74b1903) | reverse |
| [b_weak](cases_b.json) | _weakrefset.py | [162618](https://github.com/python/cpython/issues/162618) | [6076b6a68d](https://github.com/python/cpython/commit/6076b6a68df8dad54d6afb7f0639bc43cd4020c7) | forward |
| [b_braces](cases_b.json) | _ast_unparse.py | [162622](https://github.com/python/cpython/issues/162622) | [8c68eb40c1](https://github.com/python/cpython/commit/8c68eb40c1229cc9e79e16d00e4b8ae8fbbb4b54) | reverse |
| [c_alias](cases_c.json) | argparse.py | [138697](https://github.com/python/cpython/issues/138697) | [77cb39e0c7](https://github.com/python/cpython/commit/77cb39e0c7ef606ef68a0e09fd7c8c9c360f97f1) | reverse |
| [c_wrap](cases_c.json) | argparse.py | [142035](https://github.com/python/cpython/issues/142035) | [998fc4a973](https://github.com/python/cpython/commit/998fc4a973b2b5ac925d13e01693360c24803330) | reverse |
| [c_tail](cases_c.json) | unittest/util.py | [145546](https://github.com/python/cpython/issues/145546) | [ece712197d](https://github.com/python/cpython/commit/ece712197d2d23bcc80937d122e7b9f07338350e) | reverse |
| [c_counts](cases_c.json) | unittest/util.py | [163819](https://github.com/python/cpython/issues/163819) | [42aeb73bf1](https://github.com/python/cpython/commit/42aeb73bf1c337f483bb0c2d3a92e66c2df1cdef) | forward |
| [c_strings](cases_c.json) | doctest.py | [69113](https://github.com/python/cpython/issues/69113) | [100e316e53](https://github.com/python/cpython/commit/100e316e53abfff45f2a94987ee7a8622fcd3589) | reverse |
| [c_cached](cases_c.json) | doctest.py | [136914](https://github.com/python/cpython/issues/136914) | [fece15d29f](https://github.com/python/cpython/commit/fece15d29f28e89f1231afa80508c80ed28dc37d) | reverse |
