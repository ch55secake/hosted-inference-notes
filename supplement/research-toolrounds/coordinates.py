# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5"]
# ///
"""Check clipped line labels against public files and subsequent real requests."""

import hashlib
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

import numpy as np

import qwen
from lineview import LIMIT, NOTICE_LENGTH, bounded, lines, read_range, show
from replay import numbered_response
from snapshots import EDITOR, HEADER, cases, read_args, snapshot_id

HERE = Path(__file__).resolve().parent


def load_notice(root):
    # Parse one string literal as JSON data. Do not import or execute the SDK.
    line = next(
        v
        for v in (root / "sdk_constants.txt").read_text().splitlines()
        if v.startswith("TEXT_FILE_CONTENT_TRUNCATED_NOTICE:")
    )
    marker = json.loads(line.split(" = ", 1)[1].split("  #")[0])
    assert len(marker) == NOTICE_LENGTH and "\n" not in marker
    return marker


def historical_prefix(text, path, marker):
    assert len(text) > LIMIT
    return numbered_response(path, 1, (text[:LIMIT] + marker).split("\n"))


def current(text, marker):
    """Reconstruct the SDK renderer on normalized complete text."""
    if len(text) > LIMIT:
        available = LIMIT - len(marker)
        keep_head = (available + 1) // 2
        keep_tail = available - keep_head
        text = text[:keep_head] + marker + text[-keep_tail:]
    return "".join(f"{i:6}\t{row}\n" for i, row in enumerate(lines(text), 1))


def mapping(body):
    """Non-numeric seams are deliberately unaddressable."""
    found = {}
    for entry in lines(body):
        addr, sep, row = entry.partition("\t")
        assert sep
        if addr.strip() == "...":
            continue
        i = int(addr)
        assert i not in found
        found[i] = row
    return found


def head_only(text, count, max_chars, max_tokens):
    """Prefix-only control, unpadded decimal, matching both caps and source budget."""
    start = LIMIT - NOTICE_LENGTH
    raw = text[:start]
    rows = raw.split("\n")[:-1]  # complete rows only

    def render(n):
        content = "".join(f"{i}\t{row}\n" for i, row in enumerate(rows[:n], 1))
        return content + "...\t<response clipped> [prefix only]\n"

    low, high = 0, len(rows)
    while low < high:
        n = (low + high + 1) // 2
        attempt = render(n)
        if len(attempt) <= max_chars and count(attempt) <= max_tokens:
            low = n
        else:
            high = n - 1
    out = render(low)
    assert len(out) <= max_chars and count(out) <= max_tokens
    return out


def insertion_probe(original, actual, native, truth, c):
    # A unique, inert marker makes the insertion index observable directly.
    # Only a list of lines in memory changes. This probe runs no file content.
    if not actual:
        return
    target = max(actual)
    parsed = lines(original)
    assert parsed == truth
    marker = "# PROBE-INSERTION"
    while marker in parsed:
        marker += "-"
    c["insertion_probes"] += 1
    for name, index in (("sdk", native[target]), ("fixed", target)):
        assert 0 <= index <= len(parsed)
        after = parsed.copy()
        after.insert(index, marker)
        c["insertion_" + name + "_right"] += int(after.index(marker) == target)


def score_view(text, requested, marker, counter, c):
    full = lines(text)

    def count(body):
        return counter.obs(HEADER + requested + ":\n" + body)

    original = current(text, marker)
    old = mapping(original)
    sdk_cost = count(original)
    unbounded = show(text)
    compact = show(text, compact=True)
    fixed, limit = bounded(text, 1, len(original), sdk_cost, count)
    prefix = head_only(text, count, len(original), sdk_cost)
    corrected = mapping(unbounded)
    assert mapping(compact) == corrected
    # The text at the seam is a pair of fragments, outside the test of
    # complete rows. Numbering on that line is suppressed by the correction.
    side = (LIMIT - len(marker)) // 2
    seam = 1 + text[:side].count("\n")
    skipped = text[side:-side].count("\n")
    assert marker in old.pop(seam)
    source_to_label = {i if i < seam else i + skipped: i for i in old}
    assert corrected == {i: old[j] for i, j in source_to_label.items()}
    verified = {i for i, j in source_to_label.items() if i == j}
    wrong = set(corrected) - verified
    shift_equal = sum(full[source_to_label[i] - 1] == corrected[i] for i in wrong)
    c["files_displaced"] += int(bool(wrong))
    c["files_with_tail"] += int(any(i > seam for i in old))
    c["source_rows"] += len(full)
    c["complete"] += len(old)
    c["sdk_head"] += seam - 1
    c["sdk_tail"] += len(old) - seam + 1
    c["sdk_wrong_address"] += len(wrong)
    c["sdk_wrong_lookup"] += len(wrong) - shift_equal
    c["sdk_duplicate_lookup"] += shift_equal
    c["sdk_wrong_insert"] += len(wrong)  # after an earlier, still-valid line
    c["sdk_ok"] += len(verified)
    assert all(1 <= j <= len(full) for j in source_to_label.values())
    for body, policy in (
        (unbounded, "padded"),
        (compact, "compact"),
        (fixed, "bounded"),
        (prefix, "head"),
    ):
        actual = mapping(body)
        assert all(full[i - 1] == value for i, value in actual.items())
        price = count(body)
        c[policy + "_chars"] += len(body)
        c[policy + "_tokens"] += price
        c[policy + "_ok"] += len(actual)
        c[policy + "_higher_tokens"] += int(price > sdk_cost)
        c[policy + "_higher_chars"] += int(len(body) > len(original))
    assert len(fixed) <= len(original) and count(fixed) <= sdk_cost
    c["sdk_chars"] += len(original)
    c["sdk_tokens"] += sdk_cost
    c["shrunk"] += int(limit < LIMIT)
    bounded_ids = set(mapping(fixed))
    c["retained_from_sdk"] += len(bounded_ids & corrected.keys())
    c["restored_at_budget"] += len(bounded_ids & wrong)
    c["lost_at_budget"] += len(corrected.keys() - bounded_ids)
    c["files_all_rows_retained"] += int(not (corrected.keys() - bounded_ids))
    # One actual in-memory insertion for the last shared nonempty displaced
    # target. The address identity above also counts the cases for every row.
    insertion_probe(
        text,
        {i for i in bounded_ids & wrong if full[i - 1].strip()},
        source_to_label,
        full,
        c,
    )
    policies = {
        "sdk": verified,
        "padded": set(corrected),
        "bounded": bounded_ids,
        "head": set(mapping(prefix)),
    }
    return full, policies, skipped


def score_target(kind, first, last, policies, out):
    want = set(range(first, last + 1))
    assert want
    out[kind + "_verified"] += 1
    for name, exposed in policies.items():
        out[kind + "_" + name] += int(want <= exposed)
        out[kind + "_" + name + "_any"] += int(bool(want & exposed))
    for control in ("sdk", "head"):
        gained = want <= policies["bounded"] and not want <= policies[control]
        lost = want <= policies[control] and not want <= policies["bounded"]
        out[kind + "_gain_vs_" + control] += int(gained)
        out[kind + "_loss_vs_" + control] += int(lost)


def subsequent(index, requested, msgs, full, text, policies, out):
    """Only paths and verified text enter exposure scoring. No outcome labels."""
    for i in range(index + 1, len(msgs)):
        output = msgs[i]["content"] or ""
        if msgs[i]["role"] != "tool" or msgs[i]["name"] != EDITOR:
            continue
        args = read_args(msgs, i)
        if args and args["path"] == requested and "view_range" in args:
            out["range_requested"] += 1
            pair = args["view_range"]
            if not (isinstance(pair, list) and len(pair) == 2):
                continue
            a, b = pair
            if type(a) is not int or type(b) is not int or b > len(full):
                continue
            try:
                a, b = read_range(a, b, len(full))
            except ValueError:
                continue
            if numbered_response(requested, a, full[a - 1 : b]) == output:
                score_target("range", a, b, policies, out)
            continue
        if msgs[i - 1]["role"] != "assistant":
            continue
        prior = msgs[i - 1].get("tool_calls") or []
        if (
            len(prior) != 1
            or prior[0]["id"] != msgs[i]["tool_call_id"]
            or prior[0]["function"]["name"] != EDITOR
        ):
            continue
        request = json.loads(prior[0]["function"]["arguments"])
        if request.get("path") != requested:
            continue
        if request.get("command") == "insert":
            out["historical_inserts"] += 1
        if request.get("command") != "str_replace":
            continue
        out["edit_requested"] += 1
        old = request.get("old_str") or ""
        if not old or not output.startswith(f"The file {requested} has been edited."):
            continue
        out["edit_accepted"] += 1
        k = text.find(old)
        if k == -1 or text.find(old, k + 1) != -1:
            continue
        first = 1 + text.count("\n", 0, k)
        last = 1 + text.count("\n", 0, k + len(old) - 1)
        score_target("edit", first, last, policies, out)


def confidence(groups):
    # Simultaneously retain all rows belonging to each repository.
    keys = [
        "sdk_wrong_address",
        "complete",
        "range_gain_vs_sdk",
        "range_verified",
        "bounded_tokens",
        "sdk_tokens",
        "range_gain_vs_head",
        "range_loss_vs_head",
    ]
    arr = np.array(
        [[groups[k][v] for v in keys] for k in sorted(groups)], dtype=np.int64
    )
    rng = np.random.default_rng(251226)
    store = defaultdict(list)
    for _ in range(100):
        batch = arr[rng.integers(0, len(arr), (100, len(arr)))].sum(1).T
        wrong, size, gain, calls, tokens, base, gained, lost = batch
        store["wrong_address"].extend(wrong / size)
        store["matched_gain_fraction"].extend(gain / calls)
        store["token_saving_fraction"].extend(1 - tokens / base)
        store["net_range_gain_vs_head"].extend((gained - lost) / calls)
    return {k: np.quantile(v, [0.025, 0.975]).tolist() for k, v in store.items()}


def analyze(root, split, ledger):
    marker = load_notice(root)
    enc = qwen.Counter(root)
    manifests = json.loads((HERE / "snapshots.json").read_text())
    counts = Counter()
    clusters = defaultdict(Counter)
    shifts = []
    for repo, issue, msgs, found, url in cases(root, split):
        counts["issues"] += 1
        counts["calls"] += sum(m["role"] == "assistant" for m in msgs)
        counts["whole_clipped"] += len(found)
        counts["historical_inserts_all"] += sum(
            call["function"]["name"] == EDITOR
            and json.loads(call["function"]["arguments"]).get("command") == "insert"
            for m in msgs
            if m["role"] == "assistant"
            for call in m.get("tool_calls") or []
        )
        if not found:
            continue
        counts["issues_clipped"] += 1
        if not url:
            counts["unmapped"] += 1
            continue
        key = snapshot_id(url)
        digest = manifests[key]
        if len(digest) != 64:
            counts[digest] += 1
            continue
        data = (root / "source" / key).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest
        try:
            text = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            counts["not_utf8"] += 1
            continue
        index, requested = found[0]
        if (
            len(text) <= LIMIT
            or historical_prefix(text, requested, marker) != msgs[index]["content"]
        ):
            counts["prefix_mismatch"] += 1
            continue
        local = Counter(matched=1)
        full, policies, skip = score_view(text, requested, marker, enc, local)
        shifts.append(skip)
        subsequent(index, requested, msgs, full, text, policies, local)
        for kind in ("range", "edit"):
            for metric in (
                "verified",
                "requested",
                "sdk",
                "padded",
                "bounded",
                "head",
                "gain_vs_sdk",
                "gain_vs_head",
                "loss_vs_sdk",
                "loss_vs_head",
            ):
                field = kind + "_" + metric
                local["issues_" + field] += int(local[field] > 0)
        counts.update(local)
        clusters[repo].update(local)
        if ledger is not None:
            revision, path = unquote(url).split(repo + "/", 1)[1].split("/", 1)
            ledger.append(
                {
                    "split": split,
                    "key": key,
                    "issue": issue,
                    "repo": repo,
                    "base": revision,
                    "path": path,
                    "requested": requested,
                    "size": len(text),
                    "n": len(full),
                    "index": index,
                }
            )
    counts["matched_repos"] = len(clusters)
    assert counts["complete"] == counts["sdk_ok"] + counts["sdk_wrong_address"]
    assert counts["issues"] == (1605 if split == "dev" else 4701)
    return {
        "counts": dict(counts),
        "skipped_newlines": {
            "min": min(shifts),
            "median": statistics.median(shifts),
            "max": max(shifts),
            "p95": np.quantile(shifts, 0.95).item(),
        },
        "repository_intervals": confidence(clusters),
    }


if __name__ == "__main__":
    ledger = [] if len(sys.argv) > 2 else None
    results = {}
    for split in ("dev", "test"):
        results[split] = analyze(Path(sys.argv[1]), split, ledger)
        print(split, results[split]["counts"]["matched"], flush=True)
    (HERE / "coordinates.json").write_text(
        json.dumps(results, sort_keys=True, indent=2) + "\n"
    )
    if ledger is not None:
        Path(sys.argv[2]).write_text(
            "".join(
                json.dumps(item) + "\n"
                for item in sorted(ledger, key=lambda r: r["issue"])
            )
        )
