# CPython change index

Target files are copies of the [upstream release](https://github.com/python/cpython/tree/v3.15.3/Lib). A reverse change creates the faulty source from the release. A forward change repairs a defect present in that release. See [fixes.json](fixes.json) for precise locations and the [Python license](PSF-LICENSE.txt) for redistribution terms.

| Case | File | Upstream change | Applied direction |
|---|---|---|---|
| fill | textwrap.py | [139065](https://github.com/python/cpython/commit/1c598e04361dbfc9cf465f3a02f83715c11b028c) | reverse |
| width | pprint.py | [155596](https://github.com/python/cpython/commit/8759666e4c00d7b7bcf47bf44dd470b04ab5f708) | reverse |
| tiny | statistics.py | [161259](https://github.com/python/cpython/commit/a61b19b2bc3b5252163c88d78815fb7903149734) | forward |
| mean | statistics.py | [PR149246](https://github.com/python/cpython/commit/0f5cd57f80a704e67b8566f8cf5686d300db28c3) | reverse |
| power | fractions.py | [119189](https://github.com/python/cpython/commit/b9965ef282d6662145d2e05b080c811132ce6fde) | reverse |
| delimiter | configparser.py | [156353](https://github.com/python/cpython/commit/f973bd9d383e99eef58846772c69afa8ebeaf9a9) | reverse |
| blank | configparser.py | [130941](https://github.com/python/cpython/commit/c35c7353eb8fbccff2d3a6ab664426b31af00d4d) | reverse |
| action | argparse.py | [134970](https://github.com/python/cpython/commit/965c48056633d3f4b41520c8cd07f0275f00fb4c) | reverse |
| align | argparse.py | [139736](https://github.com/python/cpython/commit/72e370c910bd941806a36b01f2f57f4c53a78eed) | reverse |
| suppress | argparse.py | [80259](https://github.com/python/cpython/commit/9bcadf589ab6f7b9d309290de7a80156b6905d35) | reverse |
| closure | dataclasses.py | [148947](https://github.com/python/cpython/commit/6d7bbee1d5714a345dca5a7e4089de3c2fc0fb59) | reverse |
| slots | dataclasses.py | [142214](https://github.com/python/cpython/commit/53ec7c8fc07eb6958869638a0cad70c52ad6fcf5) | reverse |
| flags | enum.py | [116600](https://github.com/python/cpython/commit/06e29a224fac9edeba55422d2e60f2fbb88dddce) | reverse |
| wrapped | inspect.py | [137317](https://github.com/python/cpython/commit/025a2135eff848abf24f9dc52c81386eea9da397) | reverse |
| equality | inspect.py | [118404](https://github.com/python/cpython/commit/11f8348d78c22f85694d7a424541b34d6054a8ee) | reverse |
| binding | inspect.py | [130164](https://github.com/python/cpython/commit/dab456dcefd886bde44eb204dc6f1b2f14de0e9d) | reverse |
| type | inspect.py | [112006](https://github.com/python/cpython/commit/68c79d21fa791d7418a858b7aa4604880e988a02) | reverse |
| dispatch | functools.py | [143535](https://github.com/python/cpython/commit/97181bb336dcf896188ae46d87c909067375e779) | reverse |
