"""Independent reconstruction of both archived comparisons from the numeric cache."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from math import isclose
from pathlib import Path
from random import Random

BASE = Path(__file__).resolve().parent


def verify(ok, message):
    if not ok:
        raise ValueError(message)


def release():
    files = set()
    for line in (BASE / "SHA256SUMS").read_text().splitlines():
        checksum, name = line.split("  ", 1)
        verify(name == Path(name).name and name not in files, "bad filename")
        files.add(name)
        verify(
            sha256((BASE / name).read_bytes()).hexdigest() == checksum,
            "unexpected file " + name,
        )
    verify(
        {
            "cases.txt",
            "protocol.md",
            "astra.md",
            "timing.json",
            "summary.json",
            "diagnostic.json",
        }
        <= files,
        "incomplete release",
    )


def read(path, summary):
    data = path.read_bytes()
    verify(
        sha256(data).hexdigest() == summary["selected_sha256"], "input digest differs"
    )
    names = (BASE / "cases.txt").read_text().splitlines()
    cases = {name: {} for name in names}
    for line in data.splitlines():
        rec = json.loads(line)
        slots = cases[rec["case"]].setdefault(rec["code"], {})
        verify(rec["attempt"] not in slots, "duplicate attempt")
        slots[rec["attempt"]] = rec
        time = Decimal(rec["solve_seconds_decimal"]) * 100
        verify(time == int(time), "time precision differs")
        rec["time_cs"] = int(time)
        if "spend" in rec:
            # One unit is 0.1 dollars per million tokens for Sonnet.
            scale = {"S": 100, "O": 200}[rec["code"]]
            fresh = (
                rec["total_tokens"]
                - rec["output_tokens"]
                - rec["cache_read_tokens"]
                - rec["cache_write_tokens"]
            )
            verify(fresh == rec["input_tokens"], "token partition")
            base = fresh * 20 + rec["cache_read_tokens"] + 100 * rec["output_tokens"]
            verify(
                rec["spend"] == scale * (base + 25 * rec["cache_write_tokens"]),
                "short price",
            )
            verify(
                rec["long"] == scale * (base + 40 * rec["cache_write_tokens"]),
                "long price",
            )
    verify(
        len(cases) == 50
        and all(
            len(c) == 2 and all(set(group) == {1, 2, 3} for group in c.values())
            for c in cases.values()
        ),
        "design",
    )
    return cases


def manual(case, order, flag, measures, index):
    first = case[order[0]]
    second = case[order[-1]]
    counts = Counter(
        {
            "wins": 0,
            "attempts": 0,
            "pairs": 0,
            "misses": 0,
            **dict.fromkeys(measures, 0),
        }
    )
    for i in range(1, 4):
        choices = (
            [None]
            if len(order) == 1
            else [i]
            if index
            else [j for j in range(1, 4) if order[0] != order[1] or i != j]
        )
        for j in choices:
            queue = [first[i]] + ([second[j]] if j is not None else [])
            possible = any(x["reward"] for x in queue)
            counts["pairs"] += 1
            winner = 0
            for record in queue:
                counts["attempts"] += 1
                for key in measures:
                    counts[key] += record[key]
                winner = record["reward"]
                if record[flag]:
                    break
            counts["wins"] += winner
            counts["misses"] += int(possible and not winner)
    return counts


def compare_values(a, b):
    verify(
        isclose(float(a), float(b), abs_tol=1e-10, rel_tol=1e-12), "estimate differs"
    )


def policies(cases, summary, other, key):
    orders = ("S", other, "SS", other + other, "S" + other, other + "S")
    measures = ("time_cs", "output_tokens") + (
        ("spend", "long") if other == "O" else ("total_tokens",)
    )
    for gate in ("reward", "submitted"):
        for aligned in (False, True):
            view = summary[gate]
            if aligned:
                view = view["aligned" if other == "A" else "index_pairing"]
            for label in orders[-2:] if aligned else orders:
                observed = Counter()
                for case in cases.values():
                    observed.update(manual(case, label, gate, measures, aligned))
                public = view[label]
                verify(dict(observed) == public["raw_sums"], "aggregated pair sums")
                compare_values(
                    public["pass_fraction"],
                    Fraction(observed["wins"], observed["pairs"]),
                )
                compare_values(
                    public["mean_solve_seconds"],
                    Fraction(observed["time_cs"], 100 * observed["pairs"]),
                )
                compare_values(
                    public["seconds_per_success"],
                    Fraction(observed["time_cs"], 100 * observed["wins"]),
                )
                if "spend" in measures:
                    compare_values(
                        public["usd_per_success"],
                        Fraction(observed["spend"], 10**9 * observed["wins"]),
                    )
    pairs = []
    for case in cases.values():
        s = case["S"].values()
        b = case[other].values()
        success_s = sum(x["reward"] for x in s)
        success_b = sum(x["reward"] for x in b)
        values_s = sum(x[key] for x in s)
        values_b = sum(x[key] for x in b)
        pairs.append(
            (
                3 * values_s + (3 - success_s) * values_b,
                3 * values_b + (3 - success_b) * values_s,
                9 - (3 - success_s) * (3 - success_b),
            )
        )
    return pairs


def bootstrap(rows, metric, summary):
    # Independent indexed resampling with rational reductions and order statistics.
    random = Random(261230)
    effects = []
    reverse = []
    for _ in range(10_000):
        ids = random.choices(range(50), k=50)
        x = y = wins = 0
        for i in ids:
            a, b, n = rows[i]
            x += a
            y += b
            wins += n
        verify(wins > 0 and x > 0 and y > 0, "undefined replicate")
        effects.append(Fraction(100 * (y - x), y))
        reverse.append(Fraction(100 * (x - y), x))
    if metric == "spend":
        interval = summary["primary"]["percent_intervals"]["spend"]["ci95"]
    else:
        bands = summary["reward"]["uncertainty"]["intervals_percent"]
        interval = bands["primary"]["ci95"]
        reverse.sort()
        for k, index in enumerate((249, 9749)):
            compare_values(reverse[index], bands["reverse"]["ci95"][k])
    effects.sort()
    for k, index in enumerate((249, 9749)):
        compare_values(effects[index], interval[k])


def mechanism(rows):
    fixed = [(a, b) for a, b, w in rows if w == 0]
    verify(all(a == b for a, b in fixed), "unsolved contributions")
    verify(len(fixed) == sum(a == b for a, b, _ in rows), "other tie")
    return {
        "cases_without_any_observed_pass": len(fixed),
        "cases_with_exact_tie": sum(a == b for a, b, _ in rows),
        "share_sonnet_first": sum(a for a, _ in fixed) / sum(a for a, _, _ in rows),
        "share_sonnet_second": sum(b for _, b in fixed) / sum(b for _, b, _ in rows),
    }


def check_local(root):
    result = {}
    sonnet = []
    for other, key, cache, file in (
        ("O", "spend", "selected.jsonl", "summary.json"),
        ("A", "time_cs", "timing-selected.jsonl", "timing.json"),
    ):
        published = json.loads((BASE / file).read_bytes())
        cases = read(root / cache, published)
        sonnet.append(
            [
                tuple(
                    r[k]
                    for k in (
                        "case",
                        "attempt",
                        "time_cs",
                        "reward",
                        "submitted",
                        "total_tokens",
                        "output_tokens",
                    )
                )
                for c in cases.values()
                for r in c["S"].values()
            ]
        )
        pairs = policies(cases, published, other, key)
        bootstrap(pairs, key, published)
        result["S" + other + "_" + key] = mechanism(pairs)
    verify(sonnet[0] == sonnet[1], "shared Sonnet slots differ")
    raw = (
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()
    (root / "diagnostic.json").write_bytes(raw)
    if (BASE / "diagnostic.json").is_file():
        verify((BASE / "diagnostic.json").read_bytes() == raw, "diagnostic differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path)
    args = parser.parse_args()
    release()
    print("release verified")
    if args.local:
        check_local(args.local)
        print("both policy tables, paired intervals and diagnostic verified")


if __name__ == "__main__":
    main()
