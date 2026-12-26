"""Read the text-free episode ledger and regenerate the transfer tables."""

import argparse
import json
from collections import defaultdict
from itertools import chain
from pathlib import Path
from random import Random
from statistics import median
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
HARNESS = ("openhands", "sweagent")
POLICIES = ("raw", "zstd_split", "zstd_joint", "deflate_split", "deflate_joint")
CLASSES = ("shell", "replace", "other_editor", "close")
CODECS = ("zstd", "deflate")


class Row(NamedTuple):
    cohort: int
    ordinal: int
    repo: int
    task: int
    holdout: int
    assistant: int
    functions: int
    observations: int
    batch: int
    unpaired: int
    invalid: int
    shell: int
    replace: int
    other_editor: int
    raw: list
    zstd_split: list
    zstd_joint: list
    deflate_split: list
    deflate_joint: list

    @property
    def pairs(self):
        return self.shell + self.replace + self.other_editor

    @property
    def dropped(self):
        return self.batch + self.unpaired + self.invalid

    def validate(self):
        assert all(type(x) is int and x >= 0 for x in self[:14])
        assert self.pairs + self.dropped <= self.functions
        assert self.pairs <= min(self.assistant, self.observations)
        for costs in self[14:]:
            assert type(costs) is list and len(costs) == 8
            assert all(type(x) is int and x >= 0 for x in costs)
            for i, n in enumerate((*self[11:14], int(bool(self.pairs)))):
                for value in costs[2 * i : 2 * i + 2]:
                    assert value >= 5 * n and (n > 0 or value == 0)
        assert self.raw[-2:] == ([5, 5] if self.pairs else [0, 0])


def load(path):
    rows = []
    allowed = set(b"0123456789[],")
    for line in path.read_bytes().splitlines():
        assert set(line) <= allowed
        row = Row(*json.loads(line))
        row.validate()
        rows.append(row)
    assert [r[:2] for r in rows] == [(h, i) for h in range(2) for i in range(2500)]
    assert {r.repo for r in rows} == set(range(max(r.repo for r in rows) + 1))
    assert {r.task for r in rows} == set(range(5000 - 293))
    groups = {r.task: r.repo for r in rows}
    pilots = {r.repo for r in rows if r.ordinal < 120}
    for r in rows:
        assert groups[r.task] == r.repo and r.holdout == (r.repo not in pilots)
    for h in range(2):
        data = [r for r in rows if r.cohort == h]
        assert len({r.task for r in data}) == 2500
        assert len({r.repo for r in data}) == (1151, 1141)[h]
        # Independent full-shard assistant census in paper 14.
        assert sum(r.assistant for r in data) == (110718, 111014)[h]
    return rows


def reduction(split, joint):
    return 100 * (split - joint) / split if split else None


def bootstrap(rows, draws=10000):
    # One index draw advances all four byte totals. Repository IDs are
    # consecutive ranks of SHA256(lowercase repository) across both cohorts.
    totals = defaultdict(lambda: [0, 0, 0, 0])
    for row in rows:
        for i, packets in enumerate(row[15:]):
            totals[row.repo][i] += sum(packets)
    groups = [totals[k] for k in sorted(totals)]
    m = len(groups)
    samples = {codec: [] for codec in CODECS}
    randrange = Random(261225).randrange
    for _ in range(draws):
        a = b = c = d = 0
        for _ in range(m):
            z1, z2, d1, d2 = groups[randrange(m)]
            a += z1
            b += z2
            c += d1
            d += d2
        assert a and c
        samples["zstd"].append(reduction(a, b))
        samples["deflate"].append(reduction(c, d))
    assert draws % 40 == 0
    for v in samples.values():
        v.sort()
    return {
        key: [v[draws // 40 - 1], v[39 * draws // 40 - 1]] for key, v in samples.items()
    }


def summarize(rows, primary=False):
    counts = {k: sum(getattr(r, k) for r in rows) for k in Row._fields[5:14]}
    counts.update(
        episodes=len(rows),
        empty=sum(r.pairs == 0 for r in rows),
        groups=len({r.repo for r in rows}),
        pairs=sum(r.pairs for r in rows),
        dropped=sum(r.dropped for r in rows),
    )
    counts["runner_calls"] = counts["pairs"] + counts["dropped"]
    counts["other_calls"] = counts["functions"] - counts["runner_calls"]
    counts["other_observations"] = counts["observations"] - counts["pairs"]
    packets = {
        policy: [sum(v) for v in zip(*(getattr(r, policy) for r in rows), strict=True)]
        for policy in POLICIES
    }
    wire = {key: sum(v) for key, v in packets.items()}
    plain = [sum(packets["raw"][d:6:2]) - 4 * counts["pairs"] for d in range(2)]
    assert (
        sum(plain) + 8 * counts["pairs"] + 10 * (counts["episodes"] - counts["empty"])
        == wire["raw"]
    )
    result = {"counts": counts, "unframed": plain, "bytes": wire, "charges": packets}
    for codec in CODECS:
        a, b = codec + "_split", codec + "_joint"
        split, joint = packets[a], packets[b]
        paired = [(sum(getattr(r, a)), sum(getattr(r, b))) for r in rows]
        savings = [reduction(x, y) for x, y in paired if x]
        delta = [s - j for s, j in zip(split, joint, strict=True)]
        assert sum(delta) == wire[a] - wire[b]
        result[codec] = {
            "reduction_pct": reduction(wire[a], wire[b]),
            "without_close_pct": reduction(sum(split[:6]), sum(joint[:6])),
            "saved_bytes": sum(delta),
            "saved_by_direction": [sum(delta[d:6:2]) for d in range(2)],
            "saved_by_class": {
                label: delta[2 * i : 2 * i + 2] for i, label in enumerate(CLASSES)
            },
            "wins": sum(y < x for x, y in paired),
            "ties": sum(y == x for x, y in paired),
            "losses": sum(y > x for x, y in paired),
            "median_pct": median(savings) if savings else None,
        }
    if primary:
        for key, interval in bootstrap(rows).items():
            result[key]["repository_percentiles_pct"] = interval
    return result


def report(rows):
    shards = [[r for r in rows if r.cohort == h] for h in range(2)]
    primary = [[r for r in shard if r.holdout] for shard in shards]
    shared = set.intersection(*({r.task for r in data} for data in primary))
    assert (
        len(shared) == 187
        and len({r.repo for r in chain(*primary) if r.task in shared}) == 165
    )
    result = {}
    for i, label in enumerate(HARNESS):
        p = primary[i]
        assert (len(p), len({r.repo for r in p})) == ((1744, 967), (1765, 964))[i]
        result[label] = {
            "holdout": summarize(p, primary=True),
            "full": summarize(shards[i]),
            "matched": summarize([r for r in p if r.task in shared]),
            "no_runner_drops": summarize([r for r in p if r.dropped == 0]),
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path, nargs="?", default=HERE / "ledger.jsonl")
    if not __debug__:
        raise SystemExit("Enable assertions")
    print(
        json.dumps(report(load(parser.parse_args().ledger)), sort_keys=True, indent=2)
    )
