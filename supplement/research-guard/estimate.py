"""Rebuild study 24 from public numeric records. No task execution or network."""

import argparse
import json
import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache

from comparisons import diagnostic_report
from records import (
    GATE,
    HERE,
    N,
    confirmation_record,
    encode,
    load_decisions,
    membership,
    natural,
    rows,
    schedule,
    search_record,
    sha,
    us,
)
from rule import POLICIES, clean

SEED = 261224
DRAWS = 10_000
SIZES = ("7", "4")
COMPARISONS = (
    ("unique", "always"),
    ("guard", "always"),
    ("guard", "two"),
    *((k, "unique") for k in POLICIES[2:]),
)


def divide(a, b):
    return a / b if b else None


@lru_cache(maxsize=512)
def lower(k, n):
    """Invert the binomial survival probability for a 2.5% tail."""
    if not k:
        return 0.0
    lo, hi = 0.0, 1.0
    coefficients = [(i, math.comb(n, i)) for i in range(k, n + 1)]
    for _ in range(60):
        p = (lo + hi) / 2
        tail = math.fsum(c * p**i * (1 - p) ** (n - i) for i, c in coefficients)
        if tail < 0.025:
            lo = p
        else:
            hi = p
    return (lo + hi) / 2


def risk(k, n):
    if not natural(k) or not natural(n) or k > n:
        raise ValueError("Invalid binomial counts")
    return {
        "events": k,
        "n": n,
        "fraction": divide(k, n),
        "exact95": [lower(k, n), 1 - lower(n - k, n)] if n else None,
        "one_sided_upper95": 1 - 0.05 ** (1 / n) if n and not k else None,
    }


def verify_grade(g):
    assert all(type(g[k]) is bool for k in ("pack", "blind", "timed_out"))
    assert not g["blind"] or (g["pack"] and not g["timed_out"])


def verify_addition(r, previous, extra):
    needed = "all" in r["skip"] and "unique" not in r["skip"]
    assert needed == (extra is not None)
    if not needed:
        return
    key = r["confirm"]["sha"]
    assert r["id"] == previous["id"] == extra["id"]
    assert key == extra["sha"] and previous["n"] == extra["n"]
    for stage in ("reserved", "recheck"):
        verify_grade(extra[stage])
        assert extra["reused"] == (key in previous[stage])
        if extra["reused"]:
            assert extra[stage] == previous[stage][key]
        cost = extra[stage + "_us"]
        assert natural(cost) and (cost == 0) == extra["reused"]


def verify_answer(r, m, previous):
    assert r["id"] == m["id"] == previous["id"]
    assert r["search"] == search_record(m["search"])
    old = r["confirm"] if r["search"]["n"] == 1 else None
    assert old == confirmation_record(m["confirm"])
    assert ("unique" in r["skip"]) == (m["model"] is None) == (m["shadow"] is not None)
    reply = m["model"] or m["shadow"]
    if reply["sha"] is not None:
        assert reply["sha"] in previous["reserved"]
    assert not reply["green"] or (reply["valid"] and reply["sha"])
    call = reply["call"]
    assert call["stop"] in ("length", "stop")
    assert call["ms"] >= call["first_ms"] > 0 and reply["check_ms"] > 0
    assert not call["feedback_ms"] and call["input"] > 0 and 0 < call["output"] <= 512
    return reply


def load():
    choices = load_decisions()
    old = rows(GATE / "grades.jsonl")
    assert sum(v["n"] for v in old) == membership()["reserved"]
    logs = {s: rows(GATE / f"decisions-{s}.jsonl") for s in SIZES}
    receipts = json.loads((GATE / "choices.json").read_text())
    for s in SIZES:
        assert sha(encode(logs[s])) == receipts[s]["decisions"]
    additions = rows(HERE / "additions.jsonl")
    assert [v["id"] for v in additions] == [
        r["id"] for r in choices if "all" in r["skip"] and "unique" not in r["skip"]
    ]
    by_id = {r["id"]: r for r in additions}
    samples = []
    for r, prior, left, right in zip(choices, old, logs["7"], logs["4"], strict=True):
        keys = {
            m[k]["sha"]
            for m in (left, right)
            for k in ("model", "budget", "shadow", "confirm")
            if m[k] and m[k]["sha"] is not None
        }
        assert set(prior["reserved"]) == set(prior["recheck"]) == keys
        for stage in ("reserved", "recheck"):
            for g in prior[stage].values():
                verify_grade(g)
        replies = {
            s: verify_answer(r, m, prior)
            for s, m in zip(SIZES, (left, right), strict=True)
        }
        extra = by_id.get(r["id"])
        verify_addition(r, prior, extra)
        samples.append(Sample(r, replies, prior, extra))
    return samples


def state(green, grade):
    if not green:
        return "unresolved"
    return "solved" if grade["blind"] and grade["pack"] else "false"


@dataclass(frozen=True)
class Sample:
    route: dict
    replies: dict
    prior: dict
    extra: dict | None

    def result(self, size, local, stage):
        pick = self.route["confirm"] if local else self.replies[size]
        if not pick["green"]:
            return "unresolved"
        if local and self.extra is not None:
            return state(True, self.extra[stage])
        return state(True, self.prior[stage][pick["sha"]])

    def disposition(self):
        """Exhaustive switch table for all local proposals shared across models."""
        r = self.route
        return {
            "id": r["id"],
            "n": r["search"]["n"],
            "accepted_by": r["skip"],
            "local": self.result("7", True, "reserved"),
            "models": {s: self.result(s, False, "reserved") for s in SIZES},
        }


def local_work(r, policy, prefix=False):
    p = schedule(r, policy, prefix=prefix)
    m = Counter()
    if p.search:
        m["source_workers"] = 1
        m["source_us"] = r["search"]["wall_us"]
        m["source_runs"] = r["search"]["runs"]
    for d in r["drop"][: p.deletions]:
        m["deletion_workers"] += 1
        m["deletion_us"] += d["wall_us"]
        m["deletion_runs"] += d["runs"] or 0
        m["deletion_trials"] += d["examined"] or 0
        m["deletion_inner_timeouts"] += d["timeouts"] or 0
        m["deletion_outer_timeouts"] += d["outer"]
        m["deletion_aborts"] += d["aborted"]
    if p.probe:
        z = r["probe"]
        m["probe_workers"] = 1
        m["probe_us"] = z["wall_us"]
        m["probe_trials"] = z.get("tried", 0)
        m["probe_inputs"] = z.get("probes", 0)
        m["probe_observations"] = z.get("n", 0) * z.get("probes", 0)
        m["probe_outer_timeouts"] = int(z["outer"])
        m["probe_inner_timeouts"] = z.get("timeouts", 0)
    if p.confirm:
        m["confirm_workers"] = 1
        m["confirm_us"] = r["confirm"]["wall_us"]
        m["failed_confirmations"] = int(policy not in r["skip"])
    m["local_us"] = sum(
        m[k + "_us"] for k in ("source", "deletion", "probe", "confirm")
    )
    return m


def measured_work(samples):
    work = {}
    for name in (*POLICIES, "prefix"):
        counts = Counter()
        for v in samples:
            counts.update(
                local_work(
                    v.route, "guard" if name == "prefix" else name, name == "prefix"
                )
            )
        work[name] = counts
    return work


def common(samples, work):
    searches = [v.route["search"] for v in samples]
    add = [v.extra for v in samples if v.extra]
    group = Counter()
    for s in searches:
        group[
            "dirty"
            if not clean(s)
            else "zero"
            if not s["n"]
            else "unique"
            if s["n"] == 1
            else "pair"
            if s["n"] == 2
            else "larger"
        ] += 1
    union = {
        k: work[name][k]
        for k, name in (
            ("deletion_us", "stable"),
            ("deletion_workers", "stable"),
            ("probe_us", "probe"),
            ("probe_workers", "probe"),
        )
    }
    for k in ("confirm_workers", "confirm_us"):
        union[k] = work["all"][k] - work["unique"][k]
    union["new_visible_us"] = sum(
        union[k + "_us"] for k in ("deletion", "probe", "confirm")
    )
    union["all_local_us"] = union["new_visible_us"] + work["unique"]["local_us"]
    union["audits_reused"] = sum(v["reused"] for v in add)
    union["audits_new"] = len(add) - union["audits_reused"]
    for stage in ("reserved", "recheck"):
        union[stage + "_us"] = sum(v[stage + "_us"] for v in add)
        union[stage + "_timeouts"] = sum(v[stage]["timed_out"] for v in add)
    return {
        "starts": len(samples),
        "reserved": sum(v.prior["n"] for v in samples),
        "groups": group,
        "work": work,
        "collection": union,
        "source": {
            "examined": sum(q["examined"] for q in searches),
            "inner_timeouts": sum(q["timeouts"] for q in searches),
            "outer_timeouts": sum(q["outer"] for q in searches),
            "aborts": sum(q["aborted"] for q in searches),
            "interrupted_nonempty": sum(
                not clean(q) and bool(q["n"]) for q in searches
            ),
        },
    }


@dataclass(frozen=True, slots=True)
class Action:
    verdict: str
    recheck: str
    local_us: int
    calls: int = 0
    prompt: int = 0
    output: int = 0
    generation_us: int = 0
    model_check_us: int = 0
    lengths: int = 0

    @property
    def solved(self):
        return int(self.verdict == "solved")

    @property
    def false(self):
        return int(self.verdict == "false")

    @property
    def weighted(self):
        return self.prompt + 4 * self.output

    @property
    def serial_us(self):
        return self.local_us + self.generation_us + self.model_check_us

    def vector(self):
        return (self.solved, self.false, self.calls, self.weighted, self.serial_us)


def action(sample, size, policy):
    r = sample.route
    local = policy in r["skip"]
    cost = local_work(r, policy)["local_us"]
    now, again = (sample.result(size, local, k) for k in ("reserved", "recheck"))
    if local:
        return Action(now, again, cost)
    reply = sample.replies[size]
    g = reply["call"]
    return Action(
        now,
        again,
        cost,
        1,
        g["input"],
        g["output"],
        us(g["ms"]),
        us(reply["check_ms"]),
        int(g["stop"] == "length"),
    )


def totals(actions):
    a = {
        k: sum(getattr(v, k) for v in actions)
        for k in (
            "solved",
            "false",
            "calls",
            "prompt",
            "output",
            "weighted",
            "generation_us",
            "model_check_us",
            "local_us",
            "serial_us",
            "lengths",
        )
    }
    a["unresolved"] = len(actions) - a["solved"] - a["false"]
    a["recheck"] = {
        "solved": sum(x.recheck == "solved" for x in actions),
        "false": sum(x.recheck == "false" for x in actions),
        "changes": sum(x.verdict != x.recheck for x in actions),
    }
    for k in ("calls", "weighted", "serial_us"):
        a[k + "_per_solve"] = divide(a[k], a["solved"])
    return a


def displacement(new, base):
    """A nested extension can replace a request only by a visible pass."""
    changed = [(a, b) for a, b in zip(new, base, strict=True) if a.calls < b.calls]
    n = len(changed)
    assert all(a.calls <= b.calls for a, b in zip(new, base, strict=True))
    assert all(a.solved or a.false for a, _ in changed)
    assert all(
        a.verdict == b.verdict
        for a, b in zip(new, base, strict=True)
        if a.calls == b.calls
    )
    wins = sum(a.solved > b.solved for a, b in changed)
    losses = sum(a.solved < b.solved for a, b in changed)
    bad = sum(a.false for a, _ in changed)
    return {
        "added": n,
        "correct": n - bad,
        "wrong": bad,
        "gains": wins,
        "losses": losses,
        "error": risk(bad, n),
        "loss": risk(losses, n),
        "transitions": Counter(b.verdict + "-to-" + a.verdict for a, b in changed),
        "change_false": sum(a.false - b.false for a, b in changed),
        "recheck": {
            "wrong": sum(a.recheck == "false" for a, _ in changed),
            "gains": sum(
                a.recheck == "solved" and b.recheck != "solved" for a, b in changed
            ),
            "losses": sum(
                a.recheck != "solved" and b.recheck == "solved" for a, b in changed
            ),
        },
    }


def contrast(new, base, n):
    a, f, *p = new
    b, g, *q = base
    out = {"solve_pp": 100 * (a - b) / n, "false_pp": 100 * (f - g) / n}
    for k, x, y in zip(("calls", "weighted", "serial"), p, q, strict=True):
        out[k + "_saved_pct"] = 100 * (1 - x / y) if y else None
        out[k + "_per_solve_saved_pct"] = (
            100 * (1 - (x * b) / (y * a)) if a and b and y else None
        )
    return out


def intervals(point, values, draws):
    result = {}
    for k, v in point.items():
        numbers = sorted(values[k])
        undef = draws - len(numbers)
        result[k] = {
            "value": v,
            "undefined": undef,
            "ci95": [numbers[draws // 40 - 1], numbers[draws * 39 // 40 - 1]]
            if not undef
            else None,
        }
    return result


def paired(policies, comparisons=COMPARISONS, draws=DRAWS):
    """Sample whole problems. Each draw supplies every contrast for one model."""
    if draws < 40 or draws % 40:
        raise ValueError("Choose a multiple of 40 draws")
    names = list(policies)
    cohort = [
        tuple(v for outcome in group for v in outcome.vector())
        for group in zip(*(policies[k] for k in names), strict=True)
    ]
    n = len(cohort)

    def compute(rows):
        sums = list(map(sum, zip(*rows, strict=True)))
        totals = {k: sums[i * 5 : i * 5 + 5] for i, k in enumerate(names)}
        return {
            a + "-vs-" + b: contrast(totals[a], totals[b], n) for a, b in comparisons
        }

    point = compute(cohort)
    data = {k: defaultdict(list) for k in point}
    rng = random.Random(SEED)
    for _ in range(draws):
        for k, pair in compute(rng.choices(cohort, k=n)).items():
            for key, value in pair.items():
                if value is not None:
                    data[k][key].append(value)
    return {k: intervals(v, data[k], draws) for k, v in point.items()}


def model(samples, size, work):
    results = {k: [action(v, size, k) for v in samples] for k in POLICIES}
    policy = {k: totals(v) for k, v in results.items()}
    assert all(policy[k]["local_us"] == work[k]["local_us"] for k in policy)
    changes = {
        a + "-vs-" + b: displacement(results[a], results[b]) for a, b in COMPARISONS
    }
    paired_results = paired(results)
    prefix_us = (
        policy["guard"]["serial_us"]
        - work["guard"]["local_us"]
        + work["prefix"]["local_us"]
    )
    primary = changes["guard-vs-unique"]
    ci = paired_results["guard-vs-unique"]["calls_per_solve_saved_pct"]["ci95"]
    all_rate = changes["all-vs-unique"]["error"]["fraction"]
    new_rate = primary["error"]["fraction"]
    return {
        "size": size,
        "policies": policy,
        "switches": changes,
        "paired": paired_results,
        "prefix_serial_us": prefix_us,
        "favorable": bool(ci and ci[0] > 0 and primary["gains"] >= primary["losses"]),
        "larger_contributes": bool(changes["guard-vs-two"]["added"]),
        "lower_error_than_all": (new_rate < all_rate)
        if new_rate is not None and all_rate is not None
        else None,
        "undefined_draw_counts": sum(
            v["undefined"] for t in paired_results.values() for v in t.values()
        ),
    }


def report(samples):
    work = measured_work(samples)
    return {
        "seed": SEED,
        "draws": DRAWS,
        "common": common(samples, work),
        "diagnostics": diagnostic_report(samples),
        "models": {s: model(samples, s, work) for s in SIZES},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--switches", action="store_true")
    args = p.parse_args()
    if not __debug__:
        p.error("Use Python with assertions enabled")
    data = load()
    assert len(data) == N
    if args.switches:
        for v in data:
            if "all" in v.route["skip"]:
                print(encode(v.disposition()))
    else:
        print(json.dumps(report(data), indent=2, sort_keys=True, allow_nan=False))
