"""Rescore the ordered-argument transfer from numeric ledgers only."""

import json
from collections import Counter, defaultdict
from hashlib import sha256
from random import Random

from score import DRAWS, HERE, pct
from transfer import ARCHIVES, SHAPES

NAMES = ("primary", "fixed", "alternative")


def summarize_event(event):
    idx, kind, target, guess, right, *values = event
    assert idx >= 0 and kind in (0, 1) and len(values) == 9
    assert all(x in (0, 1) for x in event[2:]) and right <= guess
    counts = Counter(
        triggers=1, target_shape=target, path_guesses=guess, right_path=right
    )
    for j, name in enumerate(NAMES):
        attempted, hit, known = values[j::3]
        assert hit <= attempted <= guess and hit <= known <= target
        assert hit <= right
        if right:
            assert hit == known
        counts[name + "_attempts"] += attempted
        counts[name + "_hits"] += hit
        counts[name + "_known_path"] += known
    assert values[0] == values[1] == values[2]
    return counts


def interval(by_repo):
    keys = (
        "triggers",
        "right_path",
        "primary_hits",
        "fixed_hits",
        "alternative_hits",
        "alternative_known_path",
    )
    vectors = [tuple(v[k] for k in keys) for _, v in sorted(by_repo.items())]

    def rates(items):
        g, r, a, b, c, d = map(sum, zip(*items))
        return {
            "right_path_pct": pct(r, g),
            "primary_pct": pct(a, g),
            "fixed_pct": pct(b, g),
            "alternative_pct": pct(c, g),
            "alternative_minus_primary_pp": pct(c - a, g),
            "alternative_minus_fixed_pp": pct(c - b, g),
            "alternative_known_path_pct": pct(d, g),
        }

    point = rates(vectors)
    rng = Random(261223)
    dist = defaultdict(list)
    for _ in range(DRAWS):
        draw = rates(rng.choices(vectors, k=len(vectors)))
        for k, v in draw.items():
            if v is not None:
                dist[k].append(v)
    result = {}
    for k, v in point.items():
        vals = sorted(dist[k])
        result[k] = {
            "value": v,
            "undefined": DRAWS - len(vals),
            "ci95": [vals[249], vals[9749]] if len(vals) == DRAWS else None,
        }
    return result


def harness(rows, agent):
    by_repo = defaultdict(Counter)
    counts = Counter()
    path_first = Counter(triggers=0)
    assert len(rows) == len({r[2] for r in rows}) == SHAPES[agent][0]
    for h, repo, _, turns, editors, replacements, events in rows:
        assert h == agent and 0 <= replacements <= editors <= turns
        assert len(events) <= editors and [e[0] for e in events] == sorted(
            {e[0] for e in events}
        )
        counts.update(
            issues=1, turns=turns, first_editor=editors, first_replacement=replacements
        )
        episode = Counter()
        for event in events:
            data = summarize_event(event)
            if event[1]:
                episode.update(data)
            else:
                path_first.update(data)
        episode["issues_with_trigger"] += int(episode["triggers"] > 0)
        by_repo[repo].update(episode)
    assert len(by_repo) == SHAPES[agent][1]
    counts["repositories"] = len(by_repo)
    combined = Counter()
    for c in by_repo.values():
        combined.update(c)
    combined["repos_with_trigger"] = sum(
        row["triggers"] > 0 for row in by_repo.values()
    )
    return {
        "population": counts,
        "command_first": combined,
        "path_first": path_first,
        "paired": interval(by_repo),
    }


def summary(rows):
    for line in (HERE / "transfer.sha256").read_text().splitlines():
        check, file = line.split()
        assert sha256((HERE / file).read_bytes()).hexdigest() == check, file
    repos = [{r[1] for r in rows if r[0] == h} for h in (0, 1)]
    issues = [{r[2] for r in rows if r[0] == h} for h in (0, 1)]
    assert len(repos[0] | repos[1]) == 1258 and len(issues[0] | issues[1]) == 3046
    assert all(r[0] in (0, 1) for r in rows)
    result = {
        "overlap": {
            "repos": len(repos[0] & repos[1]),
            "issues": len(issues[0] & issues[1]),
        }
    }
    for h, label in enumerate(ARCHIVES):
        result[label] = harness([r for r in rows if r[0] == h], h)
    return result


if __name__ == "__main__":
    rows = [
        json.loads(line) for line in (HERE / "transfer.jsonl").read_text().splitlines()
    ]
    print(json.dumps(summary(rows), indent=2, sort_keys=True))
