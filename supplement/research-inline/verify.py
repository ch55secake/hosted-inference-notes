"""Check released aggregate evidence, with an optional replay of private local inputs."""

import argparse
from hashlib import sha256
from pathlib import Path

from audit import WIDTHS, cohort
from example import run
from host import summarize as summarize_host
from overfetch import replay as promotions
from report import HERE, read, source
from score import summarize
from screen import exploratory
from vectors import POLICIES


def digests(name):
    for line in (HERE / name).read_text().splitlines():
        want, rel = line.split(maxsplit=1)
        assert sha256((HERE / rel).read_bytes()).hexdigest() == want, rel


def numeric(x):
    if isinstance(x, dict):
        for value in x.values():
            numeric(value)
    elif isinstance(x, list):
        for value in x:
            numeric(value)
    else:
        assert x is None or type(x) in (int, float)


def metrics(profile, trials):
    ref = profile["single"]
    assert profile["shared"]["dispatches"] == profile["vector"]["dispatches"]
    assert ref["dispatches"] == ref["loads"] == trials["reads"]
    assert set(profile) == set(POLICIES)
    for v in profile.values():
        assert v["attempts"] == v["accepted"] + v["rejected"]
        assert v["grouped"] == v["restored"] + v["fallback"]
        assert v["saved"] == v["restored"] - v["attempts"]
        assert trials["reads"] == v["saved"] + v["dispatches"]
        assert trials["reads"] == v["load_saved"] + v["loads"]
        assert v["trials_saved"] <= trials["trials_with_candidate"]
        assert v["tasks_saved"] <= trials["tasks_with_candidate"]
        assert v["per_100_Read"] == 100 * v["saved"] / trials["reads"]
        assert v["per_100_tools"] == 100 * v["saved"] / trials["tools"]


def evaluation(split):
    d = read(split)
    numeric(d)
    assert set(d) == {"S", "O"}
    for k, v in d.items():
        c = v["cases"]
        expected = {
            ("dev", "S"): (11, 55, 5923, 500),
            ("dev", "O"): (9, 43, 5092, 174),
            ("test", "S"): (40, 200, 16439, 1952),
            ("test", "O"): (39, 187, 16232, 1118),
        }
        assert (c["tasks"], c["trials"], c["tools"], c["reads"]) == expected[split, k]
        for row in (c, v["no_background"]["cases"]):
            assert row["reads"] == sum(
                row[a]
                for a in ("singleton", "mixed", "guard", "unsupported", "candidate")
            )
        for w in WIDTHS:
            metrics(v["width"][str(w)], c)
        metrics(v["no_background"]["width8"], v["no_background"]["cases"])
        base = v["width"]["8"]
        for name, metric, policy in (
            ("beyond_whole", "saved", "whole"),
            ("beyond_single", "saved", "single"),
            ("beyond_path", "saved", "path"),
            ("loads_beyond_vector", "load_saved", "vector"),
        ):
            z = v["paired"][name]
            assert z["count"] == base["shared"][metric] - base[policy][metric]
            assert z["per_100_Read"] == 100 * z["count"] / c["reads"]
            assert z["per_100_tools"] == 100 * z["count"] / c["tools"]
        if split == "test":
            q = read("overfetch")[k]
            assert q["steps"] + q["unidentified_steps"] == c["candidate_steps"]
            assert q["reads"] + q["unidentified_reads"] == c["candidate"]
            assert q["steps"] == q["independently_enumerated"]
            assert (
                q["requested_unique_rows"] + q["minimum_extra"] <= q["all_whole_rows"]
            )
            if not q["unidentified_steps"]:
                assert q["planned_vector"] == c["candidate"] - base["shared"]["saved"]
                assert q["planned_path"] == c["candidate"] - base["path"]["saved"]


def verify(root=None, paper=None):
    digests("SHA256SUMS")
    digests("implementation.sha256")
    for name in ("overfetch", "screen", "host", "timing"):
        numeric(read(name))
    for split in ("dev", "test"):
        evaluation(split)
    assert summarize_host(read("timing")) == read("host")
    expected, stats = run("single")
    assert stats == (3, 3, 3)
    assert run("shared") == (expected, (1, 3, 2))
    if paper:
        text = paper.read_text()
        for tag, rows in source().items():
            assert text.count(f"% BEGIN {tag}\n{rows}\n% END {tag}") == 1, tag
    if root:
        digests("inputs.sha256")
        assert exploratory(root) == read("screen")
        for split in ("dev", "test"):
            assert summarize(cohort(root, split)) == read(split)
        assert promotions(root) == read("overfetch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--paper", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    verify(args.root, args.paper)
    print("All requested checks passed.")
