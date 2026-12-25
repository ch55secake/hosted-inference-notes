"""Post-hoc, deliberately optimistic checks; not a deployable scheduler.

How much did *the same finite candidate set* leave on the table? What if each
split managed to preserve the whole review's findings exactly, even when its
input and the number of model calls changed?
"""
from copy import copy
import json
from statistics import mean

from measured import HERE, corpus
from replay import PUBLIC_REPS, PROFILES, compact, samples
from sim import Choice, Env, Work, allocate


def check(held, profile):
    e = Env(nominal=512 if profile == "sol-xhigh" else 32)
    deadline = 120 if profile == "sol-xhigh" else 10
    names = ["simple", "canopy"]
    menus = {n: [] for n in names + ["oracle-" + n for n in names]}
    budget = 0.
    results = {}
    labels = []
    for row in corpus():
        if held and not row["pr"].startswith(("grafana", "keycloak", "sentry")):
            continue
        w = Work(row)
        trials = list(samples(w, row, profile, .5, PUBLIC_REPS))
        labels.append([(len(v[6]) == row["core"], v[7] == 0)
                       for v in row["reviews"][profile] for _ in range(PUBLIC_REPS)])
        for arr in menus.values():
            arr.append([])
        for g, families in w.plans().items():
            point = Choice(w, g, e)
            if "fixed" in families:
                budget += 1.1 * point.price
            outcomes = [point.run(e, *world)[0] for world in trials]
            # One choice per PR, across all three observations and all risk
            # worlds together. Only the hindsight menus get actual mean time.
            oracle = copy(point)
            oracle.time = mean(outcomes)
            results[point] = results[oracle] = outcomes
            for n in names:
                if PROFILES[n] & families:
                    menus[n][-1].append(point)
                    menus["oracle-" + n][-1].append(oracle)
    output = {}
    for name, menu in menus.items():
        selected = allocate(menu, budget)
        sums = dict(total_s=0., complete_s=0., incomplete_s=0., strict_s=0.,
                    complete=0., strict=0., complete_by_deadline=0., strict_by_deadline=0.)
        for pairs, score in zip(selected, labels):
            for plan, prob in pairs:
                for t, (all_core, no_fp) in zip(results[plan], score):
                    amount = prob / PUBLIC_REPS
                    sums["total_s"] += amount * t / 3
                    if not all_core:
                        sums["incomplete_s"] += amount * t
                        continue
                    sums["complete"] += amount
                    sums["complete_s"] += amount * t
                    sums["complete_by_deadline"] += amount * (t <= deadline)
                    if no_fp:
                        sums["strict"] += amount
                        sums["strict_s"] += amount * t
                        sums["strict_by_deadline"] += amount * (t <= deadline)
        assert abs(sums["complete_s"] + sums["incomplete_s"] - 3 * sums["total_s"]) < 1e-5
        output[name] = sums
    a, b = output["simple"], output["canopy"]
    hindsight = output["oracle-canopy"]["total_s"]
    assert hindsight <= min(b["total_s"], output["oracle-simple"]["total_s"]) + .0001
    return dict(n=3 * len(labels), deadline=deadline, results=output,
                fraction_speedup_on_incomplete=(a["incomplete_s"]-b["incomplete_s"]) /
                (3 * (a["total_s"] - b["total_s"])),
                best_mean_pct_vs_simple=100*(1-hindsight/a["total_s"]),
                best_mean_pct_vs_oracle_simple=100*(1-hindsight/output["oracle-simple"]["total_s"]))


if __name__ == "__main__":
    output = {}
    replay = json.loads((HERE / "replay.json").read_text())
    for held in (True, False):
        for suffix, profile in [("long", "sol-xhigh"), ("short", "sol-low")]:
            tag = ("held-" if held else "") + suffix
            r = output[tag] = check(held, profile)
            for arm in ("simple", "canopy"):
                assert abs(r["results"][arm]["total_s"]-replay[tag]["arms"][arm]["sum_s"]) < .0001
            print(tag, compact(r))
    (HERE / "diagnose.json").write_text(json.dumps(compact(output), indent=2) + "\n")
