"""Compare the public-source reductions against the included counters."""

import json
import math
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import audit
import measure
import paired
import sensitivity
from roster import guard


def check(a, b, prefix="root"):
    if isinstance(a, dict) and isinstance(b, dict):
        assert a.keys() == b.keys(), prefix
        for k in a:
            check(a[k], b[k], prefix + "/" + str(k))
    elif isinstance(a, list):
        assert len(a) == len(b)
        for x, y in zip(a, b, strict=True):
            check(x, y, prefix)
    elif type(a) is float:
        assert math.isclose(a, b, abs_tol=2e-8, rel_tol=1e-9), prefix
    else:
        assert a == b, prefix


def compare(name, output):
    truth = json.loads((BASE.parent / "outcomes" / (name + ".json")).read_bytes())
    check(output, truth, name)
    print("Matched", name, flush=True)


def main():
    guard()
    if len(sys.argv) != 2:
        raise SystemExit("Supply a directory with the two pinned Parquet files")
    base = Path(sys.argv[1])
    dev, m = measure.analyse(base, "dev")
    compare("development", dev)
    compare("coefficients", m)
    # Score with the archived fit to remove any local variation in the last bit.
    nom = json.loads((BASE.parent / "outcomes/coefficients.json").read_bytes())
    test, _ = measure.analyse(base, "test", nom)
    compare("comparison", test)
    compare("audit", audit.reduce(base))
    compare("paired", {k: paired.run(base, k) for k in ("dev", "test")})
    compare("order", sensitivity.run(base))
    print("Public-source checks passed.")


if __name__ == "__main__":
    main()
