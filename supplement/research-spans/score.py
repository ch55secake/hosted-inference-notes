"""Summarize numeric ledgers and resample paired repository totals."""

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from accounting import savings
from codec import ALL
from policy import choices

SIZES = ("assistant_q", "assistant_o", "event_q", "event_o", "bytes")
EXPECTED = {
    "dev": (350, 1605, 514, 898, 836, 582),
    "test": (1473, 4701, 1351, 2335, 2207, 1541),
}


def assert_numeric(row):
    if isinstance(row, list):
        for item in row:
            assert_numeric(item)
    else:
        assert type(row) is int and row >= 0


def check_event(event, calls, header):
    (
        k,
        future,
        prelude,
        qr,
        ore,
        generated,
        old_b,
        new_b,
        old_c,
        new_c,
        left,
        right,
        cr,
        mismatch,
        tail,
        first,
        entries,
    ) = event
    assert k + future + 1 == calls
    assert prelude == (qr if future else 0)
    assert qr and ore and generated
    assert old_b >= old_c > left + right
    assert new_b >= new_c >= left + right
    assert 0 <= mismatch <= cr <= 1
    assert tail in (0, 1) and first in (0, 1)
    assert entries[0][0] == header + generated + 1
    assert entries[0][5] == 0
    assert len(ALL) == len(entries)
    for i, (q, o, jq, jo, b, lost) in enumerate(entries):
        assert jq == q + qr
        assert o and jo and b and q > header and lost <= generated
        if ALL[i] not in {"native", "shortened"}:
            assert lost > 0
    if not (left or right):
        assert entries[0] == entries[-1]


def checks(rows, split):
    last = -1
    for row in rows:
        assert_numeric(row)
        (
            repo,
            calls,
            fresh,
            _cached,
            output,
            cacheable,
            header,
            matched,
            requested,
            accepted,
            file_bytes,
            events,
        ) = row
        assert last <= repo <= last + 1
        last = repo
        assert calls and fresh and output and cacheable < output and header
        assert matched in (0, 1) and (matched or not requested)
        assert requested >= accepted >= len(events)
        assert bool(file_bytes) == bool(events)
        assert not events or events[0][15] == 1
        assert sum(e[5] for e in events) <= output
        assert sorted({e[0] for e in events}) == [e[0] for e in events]
        for event in events:
            check_event(event, calls, header)
    assert (
        last + 1,
        len(rows),
        *(sum(row[i] for row in rows) for i in (7, 8, 9)),
        sum(len(row[-1]) for row in rows),
    ) == EXPECTED[split]


def count(out, base, alt):
    out.update(cheaper=int(alt < base), tie=int(alt == base), costlier=int(alt > base))


def aggregate(rows):
    population = Counter()
    lengths = defaultdict(Counter)
    selected = defaultdict(Counter)
    clusters = defaultdict(Counter)
    against_free = Counter()
    segments = defaultdict(Counter)
    deltas = defaultdict(list)
    for (
        repo,
        calls,
        fresh,
        cached,
        output,
        cacheable,
        header,
        matched,
        requested,
        accepted,
        file_bytes,
        events,
    ) in rows:
        warm = 10 * fresh + cached + 40 * output
        counts = Counter(
            issues=1,
            calls=calls,
            fresh=fresh,
            cached=cached,
            output=output,
            cacheable=cacheable,
            matched=matched,
            requested=requested,
            accepted=accepted,
            file_bytes=file_bytes,
            edited_issues=int(bool(events)),
            events=len(events),
            warm10=warm,
            generated10=warm - 9 * cacheable,
            traffic=fresh + cached,
            instruction10=(calls + 9) * 128,
        )
        group = clusters[repo]
        for ev in events:
            (
                _,
                future,
                prelude,
                qr,
                ore,
                _,
                a,
                b,
                c,
                d,
                left,
                right,
                cr,
                mismatch,
                tail,
                first,
                entries,
            ) = ev
            counts.update(
                receipt_q=qr,
                receipt_o=ore,
                old_bytes=a,
                new_bytes=b,
                old_chars=c,
                new_chars=d,
                trimmed_chars=left + right,
                contractions=int(left + right > 0),
                cr=cr,
                mismatch=mismatch,
                extends_prefix=tail,
                distinct_old=first,
                blob_bytes=a * first,
                no_consumer=int(not future),
                later=future,
                one_consumer=int(future == 1),
            )
            base = entries[0][0]
            indices = choices(entries, mismatch)
            values = {}
            for name, key in indices.items():
                data = entries[ALL.index(key)]
                q, _, _, _, _, lost = data
                values[name] = data
                selected[name][key] += 1
                sums = lengths[name]
                count(sums, base, q)
                sums.update(dict(zip(SIZES, data[:5], strict=True)))
                saves = savings(future, prelude, header, base - q, lost)
                sums.update(saves)
                if name in (
                    "range",
                    "free",
                    "menu",
                    "payload",
                    "shortened",
                    "added",
                    "guard",
                    "quote",
                    "native",
                ):
                    deltas[name].append(base - q)
                    group.update(
                        {
                            name + "_" + k: v
                            for k, v in zip(SIZES, data[:5], strict=True)
                        }
                    )
                    group.update({name + "_" + k: v for k, v in saves.items()})
            delta = values["free"][0] - values["range"][0]
            count(against_free, 0, -delta)
            deltas["range_vs_free"].append(delta)
            group["difference"] += delta
            group["range_cheaper"] += int(delta > 0)
            labels = ["extends" if tail else "visible"]
            labels.append(
                "old_lt_128" if a < 128 else "old_128_511" if a < 512 else "old_ge_512"
            )
            for label in labels:
                cell = segments[label]
                cell["n"] += 1
                for name in ("range", "free", "native", "shortened", "payload"):
                    cell[name] += values[name][2]
                    group[label + "_" + name] += values[name][2]
        group.update(counts)
        population.update(counts)
    population.update(
        repositories=len(clusters),
        matched_repos=sum(bool(g["matched"]) for g in clusters.values()),
        event_repos=sum(bool(g["events"]) for g in clusters.values()),
        positive_repos=sum(g["difference"] > 0 for g in clusters.values()),
        negative_repos=sum(g["difference"] < 0 for g in clusters.values()),
    )
    distributions = {name: [min(x), median(x), max(x)] for name, x in deltas.items()}
    output = {
        "population": dict(population),
        "lengths": dict(lengths),
        "choices": dict(selected),
        "range_vs_free_events": dict(against_free),
        "min_median_max_saved_q": distributions,
        "segments": dict(segments),
    }
    return output, list(clusters.values())


def statistics(g):
    # Each numerator is a signed saving compared with its own denominator.
    data = {}
    for alt, base in (
        ("range", "free"),
        ("range", "native"),
        ("free", "native"),
        ("range", "shortened"),
        ("payload", "range"),
        ("menu", "free"),
        ("menu", "native"),
        ("added", "free"),
        ("guard", "native"),
    ):
        for measure in ("event_q", "assistant_q", "event_o", "assistant_o"):
            native = g[base + "_" + measure]
            cost = g[alt + "_" + measure]
            data[f"{alt}_vs_{base}_{measure}"] = (native - cost, native)
    for name in ("range", "free", "menu", "payload", "shortened"):
        for scenario, base in (
            ("traffic", "traffic"),
            ("generated10", "generated10"),
            ("warm10", "warm10"),
            ("late10", "warm10"),
            ("planned_late10", "warm10"),
        ):
            data[name + "_" + scenario] = (g[name + "_" + scenario], g[base])
    data["range_instruction"] = (g["range_warm10"] - g["instruction10"], g["warm10"])
    data["range_cheaper"] = (g["range_cheaper"], g["events"])
    for label in ("extends", "visible", "old_lt_128", "old_128_511", "old_ge_512"):
        b = g[label + "_free"]
        data["range_vs_free_" + label] = (b - g[label + "_range"], b)
    return data


def paired(groups, project=statistics):
    """Compute 10,000 repository resamples with no third-party libraries."""
    items = [project(row) for row in groups]
    keys = list(items[0])
    # Integer-valued inputs. Reuse columns with identical values.
    columns = []
    indexes = {}

    def add(column):
        if column not in indexes:
            indexes[column] = len(columns)
            columns.append(column)
        return indexes[column]

    pairs = [
        [add(tuple(row[key][j] for row in items)) for j in range(2)] for key in keys
    ]
    rows = list(zip(*columns, strict=True))
    total = list(map(sum, columns))
    rng = random.Random(261226)
    replicates = [[] for _ in pairs]
    for _ in range(10000):
        draw = rng.choices(rows, k=len(rows))
        sums = list(map(sum, zip(*draw, strict=True)))
        for dist, (a, b) in zip(replicates, pairs, strict=True):
            if sums[b]:
                dist.append(100 * sums[a] / sums[b])
    summary = {}
    for name, (a, b), draw in zip(keys, pairs, replicates, strict=True):
        assert len(draw) == 10000
        draw.sort()
        summary[name] = [100 * total[a] / total[b], draw[249], draw[9749]]
    return summary


def calculate(ledger, split, bootstrap=True):
    rows = list(map(json.loads, ledger.read_bytes().splitlines()))
    checks(rows, split)
    summary, groups = aggregate(rows)
    if bootstrap:
        summary["percent"] = paired(groups)
    return summary


def main():
    if not __debug__:
        raise RuntimeError("Assertions are required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=EXPECTED)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = calculate(args.ledger, args.split)
    args.output.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    print(args.split, "Percent saved vs source-free on complete events, with interval")
    print(*data["percent"]["range_vs_free_event_q"])


if __name__ == "__main__":
    main()
