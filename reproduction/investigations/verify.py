"""Verify offline data, generated artifacts and algorithms without starting a client."""

import argparse
from collections import Counter
import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent


def check_inventory():
    inventory = ROOT / "SHA256SUMS"
    seen = set()
    if not inventory.is_file():
        raise SystemExit(
            "Use the distributed copy with SHA256SUMS, or --no-manifest for a working copy."
        )
    for line in inventory.read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        assert re.fullmatch("[a-f0-9]{64}", expected)
        assert path.resolve().is_relative_to(ROOT) and not path.is_symlink() and path.is_file()
        assert name not in seen and sha256(path.read_bytes()).hexdigest() == expected, name
        seen.add(name)
    published = {
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("*")
        if p.is_file()
        and p.name != "SHA256SUMS"
        and not p.name.startswith(".")
        and "__pycache__" not in p.parts
        and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)
    }
    assert seen == published, seen ^ published
    print("Verified", len(seen), "file digests")


def calculate():
    sys.path.insert(0, str(ROOT))
    import checks
    import example
    import explorer
    import replay
    import report

    result = report.summary()
    assert (json.dumps(result, indent=1, sort_keys=True) + "\n").encode() == (
        ROOT / "results/tables.json"
    ).read_bytes()
    assert result["repairs"]["stage"]["extension"]["same_packet"] == 14
    assert result["opening"]["8192"]["branch"]["evidence"] == 5
    assert result["crossover"]["summary"]["until_loss"] == 18
    plans = json.loads((ROOT / "study/plans.json").read_bytes())
    assert set(plans) == set(result["repairs"]["cases"])
    panel = report.get("panel")
    for issue, plan in plans.items():
        checks.inv.validate({"demo.txt": []}, plan, 8192)
        assert (
            len(json.dumps(plan, ensure_ascii=False, separators=(",", ":")).encode())
            == panel[issue]["plan_bytes"]
        )
    syms = replay.read("symbols")
    assert len(syms["files"]) == 43 and sum(len(t["lines"]) for t in syms["files"]) == 23072
    client = replay.replay()
    assert client == replay.read("symbolic_client")
    assert client["comparisons"] == 828 and client["refused"] == 14
    assert (ROOT / "explore.html").read_bytes() == explorer.render().encode()
    stats = checks.run()
    assert stats["partitions"] == 78124 and stats["streams"] == 10922 and stats["packets"] == 720
    assert stats["headers"] == 20488 and stats["hunks"] == (39060, 8360)
    # SequenceMatcher, diff display and the randomized corpus may vary across Python versions.
    assert stats["diffs"]["guarded"] > 1000
    with contextlib.redirect_stdout(io.StringIO()):
        example.demonstration()
    assert Counter(x["stage"] for x in result["repairs"]["cases"].values()) == {
        "first": 8,
        "extension": 15,
        "none": 1,
    }
    print(
        "Recomputed 24 issues, 153 historical submissions, 28 client comparisons and engineering totals"
    )
    print("Checked 29 crossover cases and 87 matched request pairs")
    print("Checked 828 symbolic comparisons including refusals and 281 distinct generated requests")
    print("Regenerated the explorer and checked the example")
    print(json.dumps(stats, sort_keys=True))


def main():
    if sys.version_info < (3, 11) or not __debug__:
        raise SystemExit("Use Python 3.11 or later with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-manifest", action="store_true", help="Omit file digests for an edited copy"
    )
    if not parser.parse_args().no_manifest:
        check_inventory()
    calculate()


if __name__ == "__main__":
    main()
