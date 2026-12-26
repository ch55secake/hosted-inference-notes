"""Offline consistency checks for the bundled results (Python standard library)."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(stem):
    return json.loads((HERE / (stem + ".json")).read_text())


def ledger(records, prefix):
    fresh, cached, output = (records[prefix + k] for k in ("fresh", "cached", "output"))
    assert records[prefix + "warm10"] == 10 * fresh + cached + 40 * output
    assert records[prefix + "cold10"] == 10 * (fresh + cached) + 40 * output


def check(split):
    base = load("replay-" + split)
    c = Counter(base["counts"])
    ledger(c, "base_")
    assert 0 < c["verified"] <= c["interval"] <= c["same_file_retry"] <= c["overshoot"]
    assert c["interval"] == sum(
        c["interval_" + k] for k in ("whole", "number", "sentinel")
    )
    assert c["interval"] == c["verified"] + c["unverified_interval"]
    assert c["interval_prose"] == 0
    assert base["meets_rule"]
    prev = 0
    for cap in (128, 256, 512, 1024, 2048, 4096):
        prefix = f"b{cap}_"
        ledger(c, prefix)
        n = c[prefix + "matched"]
        assert prev <= n <= c["verified"]
        prev = n
        assert n == c["base_calls"] - c[prefix + "calls"]
        assert c["base_output"] - c[prefix + "output"] == c[prefix + "removed_outputs"]
        assert n == sum(
            c[prefix + "matched_" + k] for k in ("whole", "number", "sentinel")
        )
        assert c["overshoot"] == n + sum(
            c[prefix + k] for k in ("unknown", "abstain", "terminal")
        )
        assert c[prefix + "benefit_warm10"] == c["base_warm10"] - c[prefix + "warm10"]
        assert c[prefix + "hits_only_warm10"] <= c[prefix + "warm10"]
    addresses = Counter(load("coordinates")[split]["counts"])
    assert addresses["issues"] == c["issues"]
    assert addresses["calls"] == c["base_calls"]
    assert addresses["issues_clipped"] == sum(
        addresses[k]
        for k in ("matched", "prefix_mismatch", "not_utf8", "unmapped", "HTTP-404")
    )
    assert (
        addresses["sdk_wrong_address"]
        == addresses["sdk_wrong_lookup"] + addresses["sdk_duplicate_lookup"]
    )
    assert addresses["sdk_ok"] + addresses["sdk_wrong_address"] == addresses["complete"]
    assert (
        addresses["complete"]
        == addresses["bounded_ok"]
        == addresses["retained_from_sdk"]
    )
    assert addresses["restored_at_budget"] == addresses["sdk_wrong_address"]
    assert addresses["lost_at_budget"] == addresses["shrunk"] == 0
    assert addresses["historical_inserts_all"] == 0
    assert addresses["insertion_fixed_right"] == addresses["insertion_probes"]
    assert addresses["insertion_sdk_right"] == 0
    for kind in ("edit_", "range_"):
        for baseline in ("sdk", "head"):
            assert addresses[kind + "bounded"] - addresses[kind + baseline] == (
                addresses[kind + "gain_vs_" + baseline]
                - addresses[kind + "loss_vs_" + baseline]
            )
        assert addresses[kind + "loss_vs_sdk"] == 0
    wire = load("wire")[split]
    assert wire["files"] == addresses["matched"]
    sensitivity = load("sensitivity")[split]
    dedup = sensitivity["address_checks"]
    assert dedup["issue_views"]["complete"] == addresses["complete"]
    assert dedup["issue_views"]["wrong"] == addresses["sdk_wrong_address"]
    for k in ("views", "wrong", "complete", "displaced", "different_lookup"):
        assert (
            dedup["issue_views"][k]
            >= dedup["unique_urls"][k]
            >= dedup["unique_raw_files"][k]
            > 0
        )
    later = sensitivity["subsequent"]
    assert later["complete_tail_rows"] == addresses["sdk_tail"]
    assert 0 < later["confirmed_tail_rows"] <= later["complete_tail_rows"]
    assert (
        0
        < later["issues_full_tail_confirmed"]
        <= later["issues_any_tail_confirmed"]
        <= addresses["files_with_tail"]
    )
    for key, cov in sensitivity["coverage"].items():
        assert cov["count"] >= cov["patch"] >= cov["sdk"]
        assert cov["loss_vs_sdk"] == 0
        assert cov["patch"] - cov["sdk"] == cov["gain_vs_sdk"]
        assert (
            cov["patch"] - cov["prefix"]
            == cov["gain_vs_prefix"] - cov["loss_vs_prefix"]
        )
        if key == "all":
            assert cov["patch"] == addresses["range_bounded"]
            assert cov["prefix"] == addresses["range_head"]
            assert cov["count"] == addresses["range_verified"]
        if key == "first_verified":
            assert cov["count"] == addresses["issues_range_verified"]
    variants = wire["variants"]
    assert variants["sdk"]["qwen"] == addresses["sdk_tokens"]
    assert variants["compact_short"]["qwen"] == addresses["bounded_tokens"]
    for metric in ("body_chars", "body_utf8_bytes"):
        assert variants["sdk"][metric] == variants["patch"][metric]
    for v in variants.values():
        assert (
            v["whole_warm10"]
            == c["base_warm10"] + 10 * v["new_delta"] + v["cached_delta"]
        )
        assert v["whole_cold10"] == c["base_cold10"] + 10 * (
            v["new_delta"] + v["cached_delta"]
        )
    g = Counter(load("gutters")[split]["counts"])
    for prefix in ("old_", "new_"):
        ledger(g, prefix)
    assert (
        g["views"]
        + g["unexpected_body"]
        + g["no_next_assistant"]
        + g["unexpected_call"]
        == g["numbered_candidates"]
    )
    assert g["rows"] == sum(g["digits_" + str(d)] for d in range(1, 13))
    assert g["rule_savings"] == sum(
        min(2, max(6 - d, 0)) * g["digits_" + str(d)] for d in range(1, 13)
    )
    for model in ("qwen", "o200k"):
        assert g[model + "_increases"] == g[model + "_rule_misses"] == 0
        assert g["old_" + model] - g["new_" + model] == g["rule_savings"]
    assert g["old_fresh"] - g["new_fresh"] == g["rule_savings"]
    assert g["old_warm10"] == c["base_warm10"]
    assert g["old_cold10"] == c["base_cold10"]
    assert g["new_output"] == g["old_output"] == c["base_output"]
    assert g["negative"] == 0
    assert g["positive"] == g["issues"] == c["issues"]
    if split == "test":
        assert (g["views"], g["rows"], g["rule_savings"]) == (62632, 4058122, 8115492)
        assert (g["over_65536"], g["recovered_65536"]) == (949, 129)
        assert (
            addresses["matched"],
            addresses["complete"],
            addresses["sdk_wrong_address"],
        ) == (1351, 583449, 287486)
        assert (c["overshoot"], c["b1024_matched"], c["b1024_affected"]) == (
            2138,
            1849,
            1425,
        )
    print(
        f"{split}: {c['issues']:,} issues, {addresses['matched']:,} matched views, "
        f"{g['rule_savings']:,} unpadding tokens, {c['b1024_matched']:,} bounded EOF matches"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without Python optimization so assertions are enabled.")
    assert (
        sha256((HERE / "protocol.md").read_bytes()).hexdigest()
        == "41fb616977bb735affb190218ae236475c7bce64d68c5688511f2164fc3cf349"
    )
    manifest = load("snapshots")
    assert len(manifest) == 1877
    assert sum(v == "HTTP-404" for v in manifest.values()) == 9
    for part in ("dev", "test"):
        check(part)
    for key, c in load("replication").items():
        assert (
            c["eligible"]
            >= c["same_file"]
            >= c["interval"]
            >= c["number_or_bare_final"]
        )
        assert c["number_or_bare_final"] >= c["number_verified"]
        if key.startswith("recent_"):
            assert c["interval_reasoning"] == c["interval"]
    print(
        "Saved result checks passed. Run the reconstruction scripts to verify against inputs."
    )
