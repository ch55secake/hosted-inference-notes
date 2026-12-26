"""Select exactly the approved comparison cells from one public HalfToken index."""

import argparse
import csv
import io
import json
import re
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
URL = "https://huggingface.co/datasets/mertdurukan/halftoken-runs/resolve/bb24d8824d322d53b4e2de9e6297bc777a02b251/runs.jsonl"
INDEX_SHA256 = "ac62544f27b6654be47d014b1c2b6de036ae0aad349391ac2160b3f37ec1508c"
DESIGN = json.loads((HERE / "method-pins.json").read_bytes())
TASKS = {
    "small": ("billing-bug", "config-spec", "ledger-feature"),
    "django": (
        "accept-header",
        "admin-deferred-fk",
        "cloned-union",
        "date-overflow",
        "jsonl-separators",
        "negated-null",
        "sliced-formset",
        "xor-joins",
    ),
}
SCREEN = "screen-django.ndjson"
DJANGO = "final-django.ndjson"
SMALL = "final-small.ndjson"
PLAN = {
    SCREEN: ("django", 2, ("stock", "stock2", "concise")),
    DJANGO: ("django", 5, ("stock", "concise")),
    SMALL: ("small", 10, ("stock", "concise")),
}
SCALE = 10**24


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(b):
    return sha256(b).hexdigest()


def pin_plan():
    lines = (HERE / "frozen.sha256").read_text().splitlines()
    check(len(lines) == 2, "missing plan pins")
    names = set()
    for line in lines:
        pin, key = line.split("  ")
        names.add(key)
        check(
            key in ("protocol.md", "method-pins.json")
            and digest((HERE / key).read_bytes()) == pin,
            "plan changed",
        )
    check(len(names) == 2, "duplicate plan pins")


def dollars(value):
    amount = Fraction(value) * SCALE
    check(amount > 0 and amount.denominator == 1, "invalid cost")
    return amount.numerator


def metadata(head):
    if not re.search(rb'"suite"\s*:\s*"(?:django|small)"', head):
        return None
    if not re.search(rb'"model"\s*:\s*"claude-sonnet-5-6"', head):
        return None
    allowed = re.search(rb'"task"\s*:\s*"([a-z-]+)"', head)
    if not allowed or allowed[1].decode() not in (*TASKS["small"], *TASKS["django"]):
        return None
    if not re.search(
        rb'"source"\s*:\s*"(?:screen-django|final-django|final-small)\.ndjson"', head
    ):
        return None
    if not re.search(rb'"arm"\s*:\s*"(?:stock2?|concise)"', head):
        return None
    row = json.loads(head.strip().rstrip(b",") + b"}")
    suite, n, arms = PLAN[row["source"]]
    check(
        row["model"] == "claude-sonnet-5-6" and row["claude"] == "2.1.358", "identity"
    )
    check(
        row["suite"] == suite
        and row["task"] in TASKS[suite]
        and row["arm"] in arms
        and 1 <= row["pair"] <= n,
        "wrong arm",
    )
    return row


def extract(blob):
    pin_plan()
    check(digest(blob) == INDEX_SHA256, "source changed")
    labels = []
    records = {}
    fingerprints = {}
    denominators = {}
    for line in blob.splitlines():
        label = metadata(line.split(b'"passed"', 1)[0])
        if not label:
            continue
        # Ignore the text-bearing suffix entirely. Scalar outcomes are available
        # before the first calls field in this exact revision.
        raw, sep, _ = line.partition(b'"calls"')
        check(sep, "unexpected index layout")
        row = json.loads(raw.strip().rstrip(b",") + b"}", parse_float=Decimal)
        labels.append(tuple(row[k] for k in DESIGN["design_fields"]))
        check(
            all(row[k] == label[k] for k in DESIGN["design_fields"]),
            "metadata conflict",
        )
        passed, of, turns = row["passed"], row["of"], row["turns"]
        check(
            type(passed) is type(of) is int and 0 <= passed <= of and of > 0,
            "bad checks",
        )
        check(type(turns) is int and turns >= 0, "turn count")
        k = (row["source"], row["task"], row["arm"], row["pair"])
        check(k not in records, "duplicate cell")
        fingerprints[k] = tuple(
            row[t]
            for t in (
                "cost",
                "input",
                "output",
                "cacheRead",
                "cacheWrite",
                "turns",
                "seconds",
                "passed",
                "of",
            )
        )
        denominators[k[:2]] = denominators.get(k[:2], set()) | {of}
        records[k] = (dollars(row["cost"]), int(passed == of), turns)
    check(
        digest(json.dumps(sorted(labels), separators=(",", ":")).encode())
        == DESIGN["sorted_design_sha256"],
        "assignment differs",
    )
    expected = {
        (source, task, arm, pair)
        for source, (suite, n, arms) in PLAN.items()
        for task in TASKS[suite]
        for arm in arms
        for pair in range(1, n + 1)
    }
    check(records.keys() == expected and len(expected) == 188, "incomplete rectangle")
    within = between = 0
    for i, (key, value) in enumerate(fingerprints.items()):
        for old_key, old in list(fingerprints.items())[:i]:
            if old == value and old_key[1:3] == key[1:3]:
                if old_key[0] == key[0]:
                    within += 1
                else:
                    between += 1
    return records, {
        "rows": len(records),
        "changing_check_counts": sum(len(s) > 1 for s in denominators.values()),
        "matches_within": within,
        "matches_screen_final": between,
    }


def fetch():
    with urlopen(URL, timeout=60) as r:
        return extract(r.read(2_000_001))


CSV_COLUMNS = ("source", "task_index", "arm", "round", "cost_usd", "full_pass", "turns")
FILES = {"screen": SCREEN, "django": DJANGO, "small": SMALL}


def record_keys():
    for label, source in FILES.items():
        suite, n, arms = PLAN[source]
        for index, task in enumerate(TASKS[suite], 1):
            for arm in arms:
                for i in range(1, n + 1):
                    yield (label, index, arm, i), (source, task, arm, i)


def decimal_text(amount):
    return f"{amount // SCALE}.{amount % SCALE:024d}".rstrip("0").rstrip(".")


def encode_projection(records):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for key, idx in record_keys():
        price, win, turns = records[idx]
        writer.writerow((*key, decimal_text(price), win, turns))
    return out.getvalue().encode()


def local():
    pin_plan()
    data = {}
    lines = (HERE / "observations.csv").read_text().splitlines()
    parsed = csv.reader(lines)
    check(next(parsed) == list(CSV_COLUMNS), "columns changed")
    for row, (key, idx) in zip(parsed, record_keys(), strict=True):
        check(tuple(row[:4]) == tuple(str(x) for x in key), "unmatched design cell")
        price, win, turns = row[4:]
        check(win in ("0", "1") and turns.isdigit(), "outcome format")
        data[idx] = dollars(Decimal(price)), int(win), int(turns)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-methods",
        action="store_true",
        help="also compare public runner digests without importing them",
    )
    args = parser.parse_args()
    data, audit = fetch()
    projected = encode_projection(data)
    check(
        projected == (HERE / "observations.csv").read_bytes(),
        "published observations changed",
    )
    check(
        audit == json.loads((HERE / "source-check.json").read_bytes()),
        "metadata check differs",
    )
    if args.check_methods:
        prefix = f"https://raw.githubusercontent.com/{DESIGN['repository']}/{DESIGN['revision']}/bench/"
        for filename in ("arms.mjs", "run.mjs", "report.mjs"):
            with urlopen(prefix + filename, timeout=30) as response:
                check(
                    digest(response.read(500000)) == DESIGN["bench/" + filename],
                    "method digest",
                )
    print("source and design check", audit)


if __name__ == "__main__":
    main()
