"""Check nearest representable root by squaring exact neighbor midpoints."""
from fractions import Fraction
import json
from math import inf, nextafter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def nearest(x, y, root):
    prod = Fraction(x)*Fraction(y)
    left = (Fraction(root) + Fraction(nextafter(root, -inf))) / 2
    right = (Fraction(root) + Fraction(nextafter(root, inf))) / 2
    # Strict bounds are sufficient here. A tie would fail the check.
    return left**2 < prod < right**2


def verify():
    tests = {
        "small normal with correction": (2.0**-510, 1.5 * 2.0**-511),
        "small normal unequal factors": (1.3 * 2.0**-498, 1.5 * 2.0**-524),
    }
    refs = json.loads((HERE / "additional-basis.json").read_text())["tiny"]
    answers = json.loads((HERE / "additional-results.json").read_text())
    for item in json.loads((HERE / "schedule.json").read_text()):
        if item["task"] != "tiny":
            continue
        ident = item["id"]
        changed = {refs["examples"][i] for i in answers["different"][ident]}
        assert changed == (set() if item["arm"] == "path" else set(tests))
        for label, (x, y) in tests.items():
            i = refs["examples"].index(label)
            candidate = float(answers["outputs"][ident][i])
            ref = float(refs["reference"][i])
            assert nearest(x, y, ref)
            if label in changed:
                assert candidate == nextafter(ref, inf) and not nearest(x, y, candidate)


if __name__ == "__main__":
    verify()
    print("Midpoint inequalities verified.")
