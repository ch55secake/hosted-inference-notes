"""Evaluate fixed, non-clairvoyant plans. python3 -B replay.py [--old]."""
from dataclasses import replace
import json
import random
from statistics import mean, median
import sys
import time

from measured import HERE, corpus, q
from sim import Choice, Env, Work, O, H, allocate

PROFILES = dict(path={"path"}, pairs={"path", "pair"}, simple={"path", "simple"},
                canopy={"path", "pair", "simple", "search"})
PUBLIC_REPS = 16  # 3 actual PR observations, 16 risk worlds each


def distribute(w, review, concentration):
    """One *hypothesis* about attribution, never used by the planner.

    Keep each published whole-PR output total and give the visible pool to
    findings' files by character weight. Split hidden work between that same
    distribution and a mechanical diff-based prior.
    """
    chars = [0.] * w.n
    for i, n in review[-1]:
        if i >= 0:
            chars[i] += n
    amount = sum(chars)
    mass = [x / amount for x in chars] if amount else [x / w.n for x in w.load]
    _, output, reasoning = review[:3]
    base = reasoning * (1 - concentration)
    lengths = [(output - base) * p + base * d / w.n for p, d in zip(mass, w.load)]
    assert abs(sum(lengths) - output) < 1e-5
    # Preserve the observed PR latency in one call (apart from the modeled
    # orchestration/check and retries); cold portion is explicitly assumed.
    pre = 1.55 + (.1 * H + sum(w.diff) + 128*w.n + sum(w.size)) / 25000
    sec = max(.001, (review[4] - pre) / output)
    return lengths, sec


def samples(w, row, profile, concentration, reps):
    rng = random.Random("canopy:2026-12-25:" + w.key)
    for v in row.get("reviews", {}).get(profile, [None]):
        for _ in range(reps):
            if v:
                lengths, sec = distribute(w, v, concentration)
            elif profile == "variable":
                # Mean 512 per assignment in expectation, controlled skew around
                # the planner's prior, NOT a recorded output in the old corpus.
                sig = 1.
                lengths = [512 * x * rng.lognormvariate(-sig**2 / 2, sig) for x in w.load]
                sec = 10.5 / 512
            else:
                lengths, sec = [512.] * w.n, 10.5 / 512
            draws = [[(rng.random(), rng.random(), rng.uniform(-1, 1)) for j in w.ids]
                     for _ in [False, True]]
            yield lengths, sec, draws


def quantile(pairs, prob):
    target = sum(weight for _, weight in pairs) * prob
    for v, weight in sorted(pairs):
        target -= weight
        if target < 1e-7:
            return v


def bootstrap(a, b):
    # Paired by PR, across the mean of all three observations and risk worlds.
    # Descriptive task resampling; these five repos are not a random population.
    rng = random.Random(20261225)
    ratios = []
    for _ in range(1500):
        ids = rng.choices(range(len(a)), k=len(a))
        ratios.append(100 * (1 - sum(b[i] for i in ids) / sum(a[i] for i in ids)))
    return [q(ratios, p) for p in (.025, .975)]


class Menu:
    def __init__(self, rows):
        self.data = []
        timings = []
        for r in rows:
            start = time.perf_counter()
            w = Work(r)
            self.data.append((w, r, w.plans()))
            timings.append(1000 * (time.perf_counter() - start))
        self.old = "pr" not in rows[0]
        print("full menu construction ms, p50/max", round(median(timings), 2), round(max(timings), 1))

    def evaluate(self, env, profile="sol-xhigh", concentration=.5, margin=.1, held=False,
                 per_pr=False, exact=False):
        cohorts = [(w, r, plans) for w, r, plans in self.data
                   if not held or w.key.startswith(("grafana", "keycloak", "sentry"))]
        reps = (12 if self.old else PUBLIC_REPS) if not exact else 1
        arms = {k: [] for k in ["fixed", "plain", *PROFILES]}
        for w, _, plans in cohorts:
            if not env.chain or env.padding:
                plans = w.plans(chain=env.chain, padding=env.padding)
            for a in arms.values():
                a.append([])
            for graph, families in plans.items():
                choice = Choice(w, graph, env)
                if "fixed" in families:
                    arms["fixed"][-1].append(choice)
                if "simple" in families or "path" in families:
                    if not choice.warms:
                        arms["plain"][-1].append(choice)
                for key, available in PROFILES.items():
                    if families & available:
                        arms[key][-1].append(choice)
        caps = [s[0].price * (1+margin) for s in arms["fixed"]]
        if not self.old:
            assert all(len(s) == 1 and s[0].calls == 1 for s in arms["fixed"])
        if per_pr:
            selected = {name: [allocate([a], cap)[0] for a, cap in zip(rows, caps)]
                        for name, rows in arms.items()}
        else:
            selected = {name: allocate(rows, sum(caps)) for name, rows in arms.items()}
        # All choices and order priorities are now fixed. Reveal held-out
        # token allocations and random delays only here.
        scale = 4 if self.old else 1
        vals = {name: [] for name in selected}
        sums = {name: [] for name in selected}
        simulated = {name: 0. for name in selected}
        additive, floor, extra_floor = 0., [], []
        for i, (w, row, _) in enumerate(cohorts):
            trials = list(samples(w, row, profile, concentration, reps))
            additive += (1 + env.retry) * O * mean(sum(l) for l, _, _ in trials)
            floor.append(mean(max(max(l), sum(l) / env.slots) * s + 1.55 + 1.27
                              for l, s, _ in trials))
            extra_floor.append(mean(max(l) / sum(l) for l, _, _ in trials))
            cached = {}
            for name, decisions in selected.items():
                total = 0.
                for point, weight in decisions[i]:
                    if point not in cached:
                        cached[point] = [point.run(env, *world) for world in trials]
                    for wall, price in cached[point]:
                        vals[name].append((wall, weight))
                        total += weight * wall / len(trials)
                        simulated[name] += weight * price / len(trials)
                sums[name].append(total)
        result = dict(changes=len(cohorts), jobs=sum(w.n for w, _, _ in cohorts),
                      budget=(additive + sum(caps)) * scale / 1e6, profile=profile,
                      hidden_concentration=concentration, environment=vars(env),
                      median_largest_job_share=median(extra_floor),
                      relaxed_floor_s=None if env.jitter else sum(floor), arms={})
        for name, decisions in selected.items():
            def tally(fn):
                return sum(weight * fn(p) for pairs in decisions for p, weight in pairs)
            price = (additive + tally(lambda p: p.price)) * scale / 1e6
            assert price <= result["budget"] + 1e-7
            result["arms"][name] = dict(
                usd=price, sampled_usd=simulated[name]*scale/1e6,
                calls=tally(lambda p: p.calls), warms=tally(lambda p: p.warms),
                padding=tally(lambda p: p.unasked),
                generation_tasks=tally(lambda p: sum(len(t.jobs) for t in p.g)),
                sum_s=sum(sums[name]), p50_s=quantile(vals[name], .5),
                p90_s=quantile(vals[name], .9), p95_s=quantile(vals[name], .95),
                forecast_s=tally(lambda p: p.time))
            assert abs(result["arms"][name]["generation_tasks"] - result["jobs"]) < 1e-6
            if not env.jitter:
                assert sum(sums[name]) >= sum(floor) - 1e-6
        a, b = sums["simple"], sums["canopy"]
        result["delta"] = dict(
            mean_pct=100*(1-sum(b)/sum(a)),
            p50_pct=100*(1-result["arms"]["canopy"]["p50_s"]/result["arms"]["simple"]["p50_s"]),
            paired_median_pct=100*median(1-y/x for x, y in zip(a, b)),
            mean_bootstrap_pr=bootstrap(a, b), wins=sum(y < x - .001 for x, y in zip(a,b)),
            losses=sum(y > x + .001 for x, y in zip(a,b)),
            wins20=sum(y <= .8*x for x, y in zip(a,b)))
        if not self.old and (held or profile == "sol-xhigh"):
            result["paired"] = [[w.key, x, y] for (w, _, _), x, y in zip(cohorts, a, b)]
        return result


def compact(x):
    if isinstance(x, float):
        return round(x, 5)
    if isinstance(x, dict):
        return {k: compact(v) for k, v in x.items()}
    if isinstance(x, list):
        return [compact(v) for v in x]
    return x


def main(old):
    if old:
        menu = Menu(json.loads((HERE.parent / "canopy/sizes.json").read_text()))
        base = Env(sec=10.5/512, warm=3)
        cases = {
            "flat": (replace(base, retry=0, warm_retry=0, extra=0, tpm=0), dict(profile="flat", exact=True)),
            "variable": (base, {}),
            "variable-two": (replace(base, slots=2), {}),
            "variable-rich": (replace(base, slots=16, tpm=4000000), {}),
            "variable-no-quota": (replace(base, tpm=0), {}),
            "variable-quota": (replace(base, tpm=375000), {}),
        }
    else:
        menu = Menu(corpus())
        base = Env()
        cases = {
            "held-long": (base, dict(held=True)),
            "held-short": (replace(base, nominal=32), dict(held=True, profile="sol-low")),
            "long": (base, {}),
            "short": (replace(base, nominal=32), dict(profile="sol-low")),
            "concentrated": (base, dict(concentration=.9)),
            "spread": (base, dict(concentration=0)),
            "no-overhead": (replace(base, extra=0), {}),
            "high-overhead": (replace(base, extra=512), {}),
            "tight": (base, dict(margin=.03)),
            "loose": (base, dict(margin=.25)),
            "per-change": (base, dict(per_pr=True)),
            "superset": (replace(base, padding=True), {}),
            "superset-loose": (replace(base, padding=True), dict(margin=.25)),
            "two": (replace(base, slots=2), {}),
            "sixteen": (replace(base, slots=16), {}),
            "slow": (replace(base, warm=8, miss=.2, jitter=.25, retry=.05, warm_retry=.1), {}),
            "barrier": (replace(base, barrier=True, chain=False), {}),
            "best-case": (replace(base, miss=0, retry=0, warm_retry=0, extra=0, tpm=0), {}),
        }
    result = {}
    for name, (e, opts) in cases.items():
        if old:
            opts = dict({"profile": "variable", "margin": 0}, **opts)
        r = result[name] = menu.evaluate(e, **opts)
        if name == "flat":
            assert abs(r["budget"] - 447.9575568) < 1e-6
        print(name, "mean / median %", round(r["delta"]["mean_pct"], 2),
              round(r["delta"]["p50_pct"], 2),
              [(k, round(s["usd"], 3), round(s["sum_s"], 1)) for k, s in r["arms"].items()], flush=True)
    path = HERE / ("original.json" if old else "replay.json")
    path.write_text(json.dumps(compact(result), separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main("--old" in sys.argv)
