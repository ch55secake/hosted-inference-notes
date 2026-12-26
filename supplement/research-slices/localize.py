"""Secondary source-coverage check. Requires CPython 3.15.3 to regenerate."""
from difflib import SequenceMatcher
import re

import cases
import prepare


def locations(key):
    """All changed original lines, or both neighbors of a pure insertion."""
    bad, good = [cases.source(key, repaired=mode).splitlines() for mode in (False, True)]
    sites = []
    for action, a, b, c, d in SequenceMatcher(None, bad, good, autojunk=False).get_opcodes():
        if action == "equal":
            continue
        target = list(range(a+1, b+1)) if b > a else [a, a+1]
        sites.append([n for n in target if 0 < n <= len(bad)])
    return sites


def annotated():
    out = {}
    for key in cases.CASES:
        _, variants = prepare.inputs(key)
        sites = locations(key)
        out[key] = {"sites": sites}
        for arm in prepare.ARMS:
            view = [int(x) for x in re.findall(r"^ *([0-9]+) \| ", variants[arm], re.M)]
            covered = [set(loc) <= set(view) for loc in sites]
            out[key][arm] = {"visible": view, "all": all(covered), "one": any(covered)}
    return out


if __name__ == "__main__":
    import json
    data = annotated()
    for arm in prepare.ARMS:
        print(arm, *(sum(row[arm][k] for row in data.values()) for k in ("one", "all")))
    print("exceptions", sum(bool(r["plain"]["visible"]) for r in data.values()))
    with open("locations.json", "w") as f:
        f.write(json.dumps(data, indent=2) + "\n")
