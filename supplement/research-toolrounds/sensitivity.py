# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5"]
# ///
"""Post-hoc checks for repeated snapshots, repeated requests and unseen suffixes."""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import qwen
from coordinates import current, head_only, load_notice
from lineview import LIMIT, NOTICE_LENGTH
from snapshots import HEADER, cases, read_args, snapshot_id

HERE = Path(__file__).resolve().parent


def verified_bounds(pair, original, prefix, source):
    """Check a range result independently against the base file at its coordinates."""
    if not isinstance(pair, list) or len(pair) != 2:
        return None
    first, last = pair
    if type(first) is not int or type(last) is not int:
        return None
    if last == -1:
        last = len(source)
    if not 1 <= first <= last <= len(source):
        return None
    body = "".join(f"{j:6}\t{source[j - 1]}\n" for j in range(first, last + 1))
    return (first, last) if prefix + body == original else None


def one(root, row, messages, manifest, encoder, marker):
    key = row["key"]
    raw = (root / "source" / key).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == manifest[key]
    text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    source = text.removesuffix("\n").split("\n")
    assert len(source) == row["n"]
    side = (LIMIT - NOTICE_LENGTH) // 2
    # Locate the suffix using its source character offset. Exclude the
    # spliced row even if a complete row happens to begin at the cut.
    h = text.count("\n", 0, side)
    t = 2 + text.count("\n", 0, len(text) - side)
    suffix = len(source) - t + 1
    assert suffix >= 0 and t >= h + 2
    wrong = suffix if t > h + 2 else 0
    files = Counter(
        views=1,
        complete=h + suffix,
        wrong=wrong,
        displaced=int(wrong > 0),
        tail=int(suffix > 0),
    )
    for i in range(t, len(source) + 1):
        files["different_lookup"] += int(source[i - 1] != source[h + 1 + i - t])
    request = row["requested"]
    header = HEADER + request + ":\n"
    base = current(text, marker)

    def count(body):
        return encoder.obs(header + body)

    prefix = head_only(text, count, len(base), count(base))
    p = prefix.count("\n") - 1
    files["prefix_rows"] += p
    files["prefix_shortened"] += int(p < text.count("\n", 0, 2 * side))
    history = Counter()
    outcomes = []
    seen = set()
    confirmed = set()
    for i in range(row["index"] + 1, len(messages)):
        args = read_args(messages, i)
        if not args or "view_range" not in args or args["path"] != request:
            continue
        history["ranges"] += 1
        pair = verified_bounds(
            args["view_range"], messages[i]["content"], header, source
        )
        if pair is None:
            continue
        first, last = pair
        history["verified"] += 1
        if last >= t:
            confirmed.update(range(max(first, t), last + 1))
        cover = Counter(
            count=1,
            sdk=int(last <= h or (first >= t and wrong == 0)),
            patch=int(last <= h or first >= t),
            prefix=int(last <= p),
        )
        cover["gain_vs_prefix"] += int(cover["patch"] and not cover["prefix"])
        cover["loss_vs_prefix"] += int(cover["prefix"] and not cover["patch"])
        cover["gain_vs_sdk"] += int(cover["patch"] and not cover["sdk"])
        cover["loss_vs_sdk"] += int(cover["sdk"] and not cover["patch"])
        outcomes.append(("all", cover))
        if history["ranges"] == 1:
            outcomes.append(("first_requested_if_verified", cover))
        if history["verified"] == 1:
            outcomes.append(("first_verified", cover))
        if pair not in seen:
            outcomes.append(("unique_per_issue", cover))
            seen.add(pair)
    history["issues_requested"] += int(history["ranges"] > 0)
    history["issues_verified"] += int(history["verified"] > 0)
    history["issues_any_tail_confirmed"] += int(bool(confirmed))
    history["issues_full_tail_confirmed"] += int(suffix and len(confirmed) == suffix)
    history["confirmed_tail_rows"] += len(confirmed)
    history["complete_tail_rows"] += suffix
    return files, history, outcomes


def analyze(root, split, ledger):
    marker = load_notice(root)
    encoder = qwen.Counter(root)
    manifest = json.loads((HERE / "snapshots.json").read_text())
    expected = json.loads((HERE / "coordinates.json").read_text())[split]["counts"]
    all_urls = set()
    all_digests = set()
    all_paths = set()
    stats = defaultdict(Counter)
    totals = Counter()
    intervals = defaultdict(Counter)
    for repo, issue, messages, _, url in cases(root, split):
        if issue not in ledger:
            continue
        row = ledger[issue]
        key = row["key"]
        digest = manifest[key]
        assert row["split"] == split and key == snapshot_id(url)
        files, history, outcomes = one(root, row, messages, manifest, encoder, marker)
        stats["issue_views"].update(files)
        if key not in all_urls:
            stats["unique_urls"].update(files)
        if digest not in all_digests:
            stats["unique_raw_files"].update(files)
        all_urls.add(key)
        all_digests.add(digest)
        all_paths.add((repo, row["path"]))
        totals.update(history)
        for kind, result in outcomes:
            intervals[kind].update(result)
    full = stats["issue_views"]
    assert full["views"] == expected["matched"]
    assert full["wrong"] == expected["sdk_wrong_address"]
    assert full["different_lookup"] == expected["sdk_wrong_lookup"]
    assert full["complete"] == expected["complete"]
    assert full["prefix_rows"] == expected["head_ok"]
    assert totals["ranges"] == expected["range_requested"]
    assert totals["verified"] == expected["range_verified"]
    assert totals["complete_tail_rows"] == expected["sdk_tail"]
    assert intervals["all"]["prefix"] == expected["range_head"]
    assert intervals["all"]["sdk"] == expected["range_sdk"]
    assert intervals["all"]["patch"] == expected["range_bounded"]
    assert intervals["first_verified"]["count"] == totals["issues_verified"]
    return {
        "unique_repo_paths": len(all_paths),
        "address_checks": stats,
        "subsequent": totals,
        "coverage": intervals,
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    path = root / "matches-all.jsonl"
    expected_hash = json.loads((HERE / "wire.json").read_text())["ledger_sha256"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected_hash
    ledger = {r["issue"]: r for r in map(json.loads, path.read_text().splitlines())}
    output = {}
    for split in ("dev", "test"):
        output[split] = analyze(root, split, ledger)
        print(split, output[split]["address_checks"]["unique_raw_files"], flush=True)
    (HERE / "sensitivity.json").write_text(
        json.dumps(output, indent=2, sort_keys=True) + "\n"
    )
