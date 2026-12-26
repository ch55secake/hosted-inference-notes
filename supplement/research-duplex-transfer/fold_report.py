"""Validate the separate exploratory ledger, with direct ties to the fixed ledger."""

import argparse
import json
from pathlib import Path
from typing import NamedTuple

import report

CONTRASTS = (
    ("fold_raw", "raw"),
    ("fold_split3", "split3"),
    ("fold_joint3", "joint3"),
    ("fold_split9", "split9"),
    ("fold_joint3", "split9"),
    ("fold_joint3", "fold_split3"),
    ("joint3", "split9"),
    ("split9", "split3"),
)


class Extra(NamedTuple):
    cohort: int
    ordinal: int
    runs: list
    lines: list
    fold_raw: list
    fold_split3: list
    fold_joint3: list
    split9: list
    fold_split9: list

    def validate(self, row):
        assert self[:2] == row[:2]
        for field in self[2:]:
            assert isinstance(field, list)
            assert all(type(x) is int and x >= 0 for x in field)
        assert len(self.runs) == len(self.lines) == 3
        for charge in self[4:]:
            assert len(charge) == 8
            for j, n in enumerate((*row[11:14], int(bool(row.pairs)))):
                for size in charge[2 * j : 2 * j + 2]:
                    assert size >= 5 * n and (n or not size)
        # Folding affects only the replies. Independent request streams must
        # be exactly the same size, including their closing markers.
        for plain, folded in (
            (row.raw, self.fold_raw),
            (row.zstd_split, self.fold_split3),
            (self.split9, self.fold_split9),
        ):
            assert plain[::2] == folded[::2]
        assert self.fold_raw[-2:] == row.raw[-2:]
        for i, (n, k, lines) in enumerate(
            zip(row[11:14], self.runs, self.lines, strict=True)
        ):
            assert k <= n and lines >= 4 * k and bool(k) == bool(lines)
            # Each removed prefix takes 7 to 10 bytes, followed by one
            # 13-byte header per run or a one-byte escape for an unchanged reply.
            removed = row.raw[2 * i + 1] - self.fold_raw[2 * i + 1] + 13 * k + (n - k)
            assert 7 * lines <= removed <= 10 * lines


def load(path, original):
    data = []
    chars = set(b"0123456789[],")
    for base, line in zip(original, path.read_bytes().splitlines(), strict=True):
        assert set(line) <= chars
        followup = Extra(*json.loads(line))
        followup.validate(base)
        data.append((base, followup))
    return data


def summary(data):
    totals = {
        "raw": [sum(a.raw) for a, _ in data],
        "split3": [sum(a.zstd_split) for a, _ in data],
        "joint3": [sum(a.zstd_joint) for a, _ in data],
    }
    for key in Extra._fields[4:]:
        totals[key] = [sum(getattr(e, key)) for _, e in data]
    sizes = {k: sum(v) for k, v in totals.items()}
    result = {
        "episodes": len(data),
        "responses": sum(r.pairs for r, _ in data),
        "episodes_with_folds": sum(bool(sum(e.runs)) for _, e in data),
        "folds": sum(sum(e.runs) for _, e in data),
        "folds_by_class": [sum(e.runs[i] for _, e in data) for i in range(3)],
        "lines": sum(sum(e.lines) for _, e in data),
        "lines_by_class": [sum(e.lines[i] for _, e in data) for i in range(3)],
        "bytes": sizes,
    }
    for method, base in CONTRASTS:
        baseline = totals[base]
        trial = totals[method]
        paired = list(zip(baseline, trial, strict=True))
        result[method + "_vs_" + base] = {
            "saved": sizes[base] - sizes[method],
            "reduction_pct": report.reduction(sizes[base], sizes[method]),
            "wins": sum(y < x for x, y in paired),
            "ties": sum(y == x for x, y in paired),
            "losses": sum(y > x for x, y in paired),
        }
    return result


def summarize(data):
    return {
        label: summary([(r, e) for r, e in data if r.cohort == h and r.holdout])
        for h, label in enumerate(report.HARNESS)
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "ledger", type=Path, nargs="?", default=report.HERE / "folds.jsonl"
    )
    if not __debug__:
        raise SystemExit("Enable assertions")
    baseline = report.load(report.HERE / "ledger.jsonl")
    print(
        json.dumps(
            summarize(load(parser.parse_args().ledger, baseline)),
            sort_keys=True,
            indent=2,
        )
    )
