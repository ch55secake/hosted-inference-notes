"""Re-score fixed policy choices under a separate, more generous audit."""

import json
import sys
from copy import deepcopy
from pathlib import Path

from analysis import CONTROL, DIRECT, RETRIES, path, summary
from experiment import rows
from recheck import check


def rescore(ledger, repeated):
    report = check(ledger, repeated)
    revised = deepcopy(ledger)
    for row, retest in zip(revised, repeated, strict=True):
        for m in list(row["meta"].values()) + list(row["local"].values()):
            if m["sha"] is None:
                continue
            new = retest["scores"][m["sha"]]
            # Keep the original visible decision. An answer that no longer
            # passes the examples under independent replay counts as failed.
            m["blind"] = new["green"] and new["blind"]
            m["pack"] = new["green"] and new["pack"]
    methods = (
        DIRECT
        + CONTROL
        + (RETRIES if any("retry" in r["calls"] for r in ledger) else ())
    )
    out = {}
    for method in methods:
        a = [path(r, method) for r in ledger]
        b = [path(r, method) for r in revised]
        assert all(
            u.calls == v.calls and u.green == v.green for u, v in zip(a, b, strict=True)
        )
        out[method] = {
            "solved": sum(v.good for v in b),
            "gains": sum(v.good and not u.good for u, v in zip(a, b)),
            "losses": sum(u.good and not v.good for u, v in zip(a, b)),
            "calls_per_solve": summary(b)["calls_per_solve"],
        }
    report["sensitivity"] = out
    return report


if __name__ == "__main__":
    print(
        json.dumps(
            rescore(*[rows(Path(p)) for p in sys.argv[1:]]), sort_keys=True, indent=2
        )
    )
