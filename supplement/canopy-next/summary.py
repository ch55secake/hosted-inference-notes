"""Compact, derived tables for other researchers or offline displays."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
measured, replay, diag, old = [json.loads((HERE / (name + ".json")).read_text())
                                for name in ("measured", "replay", "diagnose", "original")]


def keep(r, names):
    return {k: round(r[k], 5) for k in names.split()}


report = {
    "date": "2026-12-25",
    "source": "https://github.com/ironbee-ai/code-review-benchmarks/tree/d7300e86b568dad527f501f50510ab5bdbff3bb5",
    "observed_whole_pr": {k: keep(row, "n output_per_file median_s complete strict")
                          for k, row in measured["scores"].items() if not k.endswith("-default")},
    "simulated_launches_sonnet_low": {
        k: keep(row, "PRs usd p50_s p50_first_all_core_if_any core_fraction_returned_by_15s")
        for k, row in measured["gate"]["sonnet-low"].items()
        if k in ("8s", "full", "prewarm", "start", "zero")},
    "simulated_partitions": {},
    "notes": "No live split tests. USD per portfolio, expected. Held = Grafana/Keycloak/Sentry. Quality diagnostic inherits whole-PR labels; see README.md."
}
for k in ("held-long", "held-short", "long", "short", "superset-loose", "variable"):
    r = (old if k == "variable" else replay)[k]
    entry = dict(changes=r["changes"], jobs=r["jobs"], usd=r["budget"])
    for arm in ("simple", "canopy"):
        pts = r["arms"][arm]
        assert abs(pts["usd"] - entry["usd"]) < .0001
        entry[arm] = dict(mean_s=round(pts["sum_s"]/r["changes"], 3), **keep(pts, "p50_s p95_s"))
    entry.update(keep(r["delta"], "mean_pct p50_pct paired_median_pct wins losses"))
    if k in diag:
        entry.update(keep(diag[k], "best_mean_pct_vs_simple best_mean_pct_vs_oracle_simple"))
    report["simulated_partitions"][k] = entry
(HERE / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
