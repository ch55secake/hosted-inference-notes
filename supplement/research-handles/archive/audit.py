"""Check stored arithmetic, frozen input digests and the price table offline."""

import hashlib
import json
from pathlib import Path

from labels import DIGEST, MODE, NOTE

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def adaptive(split, saved):
    result = json.loads((HERE / f"adaptive-{split}.json").read_text())
    assert result["split"] == split
    counts = result["counts"]
    for k in ("eligible", "issues", "rows", "repositories", "candidates"):
        assert counts[k] == saved["cohort"][k]
    selected = result["totals"]["adaptive_each"]
    old = result["totals"]["padded"]
    base = result["totals"]["absolute"]
    for k, v in base.items():
        assert saved["totals"]["absolute"][k] == v
    for rec in (selected, old, base):
        assert rec["calls"] == saved["cohort"]["assistant_turns"]
        assert rec["output"] == old["output"]
        assert rec["warm10"] == 10 * rec["fresh"] + rec["cached"] + 40 * rec["output"]
        assert rec["cold10"] == 10 * (rec["fresh"] + rec["cached"]) + 40 * rec["output"]
    options = saved["totals"] | {"adaptive_each": selected}
    for name, row in options.items():
        deltas = result["differences"][name]
        for metric in base:
            assert row[metric] + deltas[metric + "_gain_vs_padded"] == old[metric]
            assert row[metric] + deltas[metric + "_gain_vs_compact"] == base[metric]
    for key in ("qwen", "o200k"):
        changes = counts[key + "_changed_views"]
        assert (
            changes == saved["pairs"]["dictionary_each_vs_absolute"][key + "_shorter"]
        )
        assert changes == result["overhead_sweep"]["16"][key + "_views"]
        assert (
            base[key] - selected[key] == result["overhead_sweep"]["16"][key + "_saving"]
        )
        assert selected[key] <= min(base[key], options["dictionary_each"][key])
        assert old[key] - base[key] == (8115492 if split == "test" else 2775711)
    assert base["qwen"] - selected["qwen"] == base["fresh"] - selected["fresh"]
    return selected


def check(split):
    saved = json.loads((HERE / f"{split}.json").read_text())
    assert saved["split"] == split
    assert saved["protocol_sha256"] == digest(HERE / "protocol.md")
    assert saved["dictionary_sha256"] == DIGEST
    assert saved["note"] == NOTE
    sizes = saved["cohort"]
    assert (
        sizes["eligible"]
        + sum(
            sizes.get(k, 0)
            for k in ("unexpected_body", "no_consumer", "unexpected_call")
        )
        == sizes["candidates"]
    )
    assert sizes["whole"] + sizes["ranged"] == sizes["eligible"]
    assert sizes["previous_path_different_first"] <= sizes["repeated_path"]
    assert sizes["max_rows"] > 0
    if split == "test":
        assert (
            sizes["eligible"],
            sizes["rows"],
            sizes["issues"],
            sizes["assistant_turns"],
        ) == (62632, 4058122, 4701, 299479)
    else:
        profile = json.loads((HERE / "development.json").read_text())
        for k, v in profile["counts"].items():
            if k not in ("first_gt_one", "calls"):
                assert sizes[k] == v
        assert sizes["assistant_turns"] == profile["counts"]["calls"]
    variants = saved["totals"]
    base = variants["absolute"]
    if split == "test":
        # Independent counts from the original unpadding study (gutters.json).
        widths = (228657, 1598303, 2070017, 160417, 704, 24)
        assert sum(widths) == sizes["rows"]
        for field, chunk in (("qwen", 1), ("o200k", 3)):
            expected_saving = sum(
                (d // chunk) * count for d, count in enumerate(widths)
            )
            assert expected_saving == base[field] - variants["dictionary"][field]
    for name, rec in variants.items():
        assert rec["calls"] == sizes["assistant_turns"]
        assert rec["issues"] == sizes["issues"]
        assert rec["views"] == sizes["eligible"]
        assert rec["output"] == base["output"]
        assert rec["warm10"] == 10 * rec["fresh"] + rec["cached"] + 40 * rec["output"]
        assert rec["cold10"] == 10 * (rec["fresh"] + rec["cached"]) + 40 * rec["output"]
        assert rec["fresh"] - base["fresh"] == rec["qwen"] - base["qwen"]
        assert (
            sum(rec["issues_" + k + "_warm"] for k in ("lower", "equal", "higher"))
            == rec["issues"]
        )
        for limit in (8192, 16384, 32768, 65536, 131072):
            assert rec[f"over_{limit}"] == (
                base[f"over_{limit}"] + rec[f"lost_{limit}"] - rec[f"recovered_{limit}"]
            )
        plain = variants[name.partition("_")[0]]
        for k in ("o200k", "qwen"):
            assert rec["label_" + k] == plain["label_" + k]
            assert plain[k + "_isolation_misses"] == 0
            assert rec[k] == plain[k] + rec["notes"] * 16
            assert plain[k] - base[k] == plain["label_" + k] - base["label_" + k]
            assert rec["label_" + k] >= sizes["rows"]
        if name.endswith("_each"):
            assert rec["notes"] == rec["views"] - (
                sizes["over_capacity"] if name.startswith("dictionary") else 0
            )
        elif name.endswith("_once"):
            assert rec["notes"] == rec["first_transformed"] <= rec["issues"]
        else:
            assert rec["notes"] == 0
    for name, pair in saved["pairs"].items():
        a, b = name.split("_vs_")
        for k in ("qwen", "o200k"):
            assert pair[k + "_gain"] == variants[b][k] - variants[a][k]
            assert (
                sum(pair[k + "_" + suffix] for suffix in ("shorter", "longer", "same"))
                == sizes["eligible"]
            )
    for metric, ci in saved["repository_intervals"].items():
        name, _, field = metric.rpartition("_")
        assert ci[0] <= 1 - variants[name][field] / base[field] <= ci[1]
    selected = adaptive(split, saved)
    print(split, sizes["eligible"], "eligible views")
    print("mode                    Qwen       o200k    warm gain   cold gain")
    for name in MODE:
        for suffix in ("",) if name == "absolute" else ("", "_once", "_each"):
            level = name + suffix
            n = variants[level]
            warm = 1 - n["warm10"] / base["warm10"]
            cold = 1 - n["cold10"] / base["cold10"]
            print(
                f"{level:18} {n['qwen']:10,}  {n['o200k']:10,}  {warm:10.4%}  {cold:10.4%}"
            )
    print(
        f"adaptive_each      {selected['qwen']:10,}  {selected['o200k']:10,}  "
        f"{1 - selected['warm10'] / base['warm10']:10.4%}  "
        f"{1 - selected['cold10'] / base['cold10']:10.4%}"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions before running these checks.")
    for line in (HERE / "frozen.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        assert digest(HERE / name) == expected
    for part in ("dev", "test"):
        check(part)
