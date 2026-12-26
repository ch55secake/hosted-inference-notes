"""Post-hoc analysis of partial acceptance and the fallback choice, from lengths only."""

import argparse
import json
from collections import Counter, defaultdict
from random import Random

from score import DRAWS, HERE, SEED, SIZES, decode, outcome, pct

POLICIES = ("primary", "fixed", "alt")


def rows_by_policy(event):
    # Availability of a pair is known at proposal time. Never select by k or n.
    data = event.proposals
    paired = bool(data["ends"][0])
    alternative = data["ends"] if paired else data["fixed"]
    label = "both" if paired else "fallback" if alternative[0] else "abstain"
    return label, (data["primary"], data["fixed"], alternative)


def paired(repository):
    order = (
        "tokens",
        "triggers",
        "primary_u",
        "fixed_u",
        "alt_u",
        "primary_d",
        "fixed_d",
        "primary_h",
        "fixed_h",
        "primary_hits",
        "alt_hits",
        "alt_h",
    )
    values = [tuple(row[x] for x in order) for _, row in sorted(repository.items())]

    def rates(records):
        sums = dict(zip(order, map(sum, zip(*records)), strict=True))
        tokens, triggers = sums["tokens"], sums["triggers"]
        partial_gain = sums["primary_u"] - sums["fixed_u"]
        proposal_cost = sums["primary_d"] - sums["fixed_d"]
        return {
            "primary_minus_fixed_partial_pp": pct(partial_gain, tokens),
            "primary_minus_fixed_partial_linear025_pp": pct(
                partial_gain - 0.25 * proposal_cost, tokens
            ),
            "alternative_minus_fixed_partial_pp": pct(
                sums["alt_u"] - sums["fixed_u"], tokens
            ),
            "alternative_minus_primary_hits_pp": pct(
                sums["alt_hits"] - sums["primary_hits"], triggers
            ),
            "alternative_minus_primary_output_pp": pct(
                sums["alt_h"] - sums["primary_h"], tokens
            ),
            "primary_minus_fixed_exact_pp": pct(
                sums["primary_h"] - sums["fixed_h"], tokens
            ),
        }

    point = rates(values)
    rng = Random(SEED)
    dist = defaultdict(list)
    for _ in range(DRAWS):
        output = rates(rng.choices(values, k=len(values)))
        for key, val in output.items():
            if val is not None:
                dist[key].append(val)
    result = {}
    for key, val in point.items():
        items = sorted(dist[key])
        result[key] = {
            "value": val,
            "undefined": DRAWS - len(items),
            "ci95": [items[249], items[9749]] if len(items) == DRAWS else None,
        }
    return result


def analysis(rows):
    """Fields d, u and h count proposed, partial-credit and fully matched positions."""
    cells = defaultdict(Counter)
    clusters = defaultdict(Counter)
    for row in rows:
        repo, tokens, events = row[0], row[3], row[-1]
        cluster = clusters[repo]
        cluster["tokens"] += tokens
        cluster["triggers"] += len(events)
        for raw in events:
            event = decode(raw)
            event.check()
            group, proposals = rows_by_policy(event)
            values = Counter(triggers=1)
            for name, proposal in zip(POLICIES, proposals, strict=True):
                a, h, d, u = outcome(event.n, proposal)
                values[name + "_attempts"] = a
                values[name + "_hits"] = h
                values[name + "_d"] = d
                values[name + "_u"] = u
                values[name + "_h"] = h * event.n
                values[name + "_miss_credit"] = u - h * event.n
            assert (
                values["primary_attempts"]
                == values["fixed_attempts"]
                == values["alt_attempts"]
            )
            for pair in POLICIES:
                for field in ("hits", "d", "u", "h"):
                    key = pair + "_" + field
                    cluster[key] += values[key]
            cells[group].update(values)
            cells["all"].update(values)
    totals = cells["all"]
    win = totals["primary_h"] - totals["fixed_h"]
    loss = totals["fixed_u"] - totals["primary_u"]
    excess = totals["fixed_d"] - totals["primary_d"]
    t = sum(row["tokens"] for row in clusters.values())
    return {
        "groups": cells,
        "tokens": t,
        "contrast": {
            "more_matched_tokens": win,
            "fewer_partial_positions": loss,
            "fewer_proposed_tokens": excess,
            "tie_miss_credit_fraction": win / (win + loss) if win + loss else None,
            "tie_marginal_position_cost": loss / excess if excess else None,
        },
        "paired": paired(clusters),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=SIZES)
    args = parser.parse_args()
    raw_rows = [
        json.loads(line)
        for line in (HERE / f"events-{args.split}.jsonl").read_text().splitlines()
    ]
    print(json.dumps(analysis(raw_rows), indent=2, sort_keys=True))
