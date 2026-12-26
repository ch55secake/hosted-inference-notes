"""Offline cost and outcome reconstruction from text-free ledgers."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import random
from statistics import median

from commitments import summarize
from online import HERE, file_digest, rows
from checkpoint import signature

SEED = 261218
N = 384
DRAWS = 10000
MODES = ("always", "first", "budget")
PHASES = ("first", "budget", "shadow")


def us(ms):
    return round(1000 * ms)


def valid_size(a):
    return type(a) is int and a >= 0


@dataclass(frozen=True)
class Outcome:
    solved: int
    false: int
    calls: int
    input: int
    output: int
    generation: int
    model_checks: int
    feedback: int
    local: int

    @property
    def cost(self):
        return self.input + 4 * self.output

    @property
    def elapsed(self):
        return self.generation + self.model_checks + self.feedback + self.local

    def vector(self):
        return (1, self.solved, self.false, self.calls, self.cost, self.elapsed)


def action(row, grades, name, audit):
    """Compute an outcome under a fixed route, revealing grades only at the end."""
    m = row["model"]
    local = 0
    if name == "always":
        pick = m or row["shadow"]
        calls = [pick]
    else:
        c = row["confirm"]
        local = us(row["search"]["wall_ms"]) + (us(c["check_ms"]) if c else 0)
        pick = m or c
        calls = [m] if m else []
        if name == "budget" and row["budget"]:
            assert m and not m["green"]
            pick = row["budget"]
            calls.append(pick)
    accepted = bool(pick["green"])
    solved = accepted and grades[audit][pick["sha"]]["blind"]
    return Outcome(
        int(solved),
        int(accepted and not solved),
        len(calls),
        sum(a["call"]["input"] for a in calls),
        sum(a["call"]["output"] for a in calls),
        sum(us(a["call"]["ms"]) for a in calls),
        sum(us(a["check_ms"]) for a in calls),
        sum(us(a["call"]["feedback_ms"]) for a in calls),
        local,
    )


def validate(decisions, grades, size, sealed):
    """Independently reconstruct each routing decision from public metadata."""
    receipts = sealed["receipts"]
    assert summarize(size, decisions, receipts) == sealed
    assert len(decisions) == len(grades) == N
    assert all(s["model"] == signature(size) for s in receipts["startup"])
    # Grouped prompt generation occurred in three strictly separated phases.
    for a, b in zip(PHASES[:-1], PHASES[1:], strict=True):
        assert receipts[a]["end_ns"] <= receipts[b]["start_ns"]
    budget, failures = [], []
    by_phase = defaultdict(list)
    skip = 0
    for row, label in zip(decisions, grades, strict=True):
        assert row["id"] == label["id"]
        s, c = row["search"], row["confirm"]
        assert 0 <= s["n"] <= s["examined"] <= 192 and s["wall_ms"] > 0
        assert (s["n"] > 0) == bool(s["sha"]) == (s["first_index"] is not None)
        assert (c is not None) == (
            s["n"] == 1 and not (s["timeouts"] or s["aborted"] or s["worker_timeout"])
        )
        approved = bool(c and c["same"] and c["green"])
        assert (row["model"] is None) == approved == (row["shadow"] is not None)
        if approved:
            skip += 1
        elif not row["model"]["green"]:
            failures.append(row["id"])
        if row["budget"]:
            budget.append(row["id"])
        for k in ("model", "confirm", "budget", "shadow"):
            v = row[k]
            if v is None:
                continue
            assert v["check_ms"] > 0 and (not v["green"] or v["valid"])
            if v["sha"] is not None:
                assert v["sha"] in label["reserved"] and v["sha"] in label["recheck"]
            else:
                assert not v["valid"]
            if k == "confirm":
                assert "call" not in v
            else:
                log = v["call"]
                assert valid_size(log["input"]) and log["input"] > 0
                assert 0 < log["output"] <= 512 and log["ms"] >= log["first_ms"] > 0
                assert log["stop"] in ("stop", "length")
                assert (log["feedback_ms"] > 0) == (k == "budget")
                assert len(log["prompt_sha"]) == len(log["answer_sha"]) == 64
                by_phase["first" if k == "model" else k].append(log)
    assert budget == failures[:skip]
    for phase in PHASES:
        logs = by_phase[phase]
        rec = receipts[phase]
        assert len(logs) == rec["calls"]
        assert rec["starts"] == (N if phase == "first" else len(logs))
        prior = 0 if rec["resumed"] else rec["start_ns"]
        for item in logs:
            assert prior <= item["start_ns"] <= item["end_ns"] <= rec["end_ns"]
            prior = item["end_ns"]
    assert len(by_phase["first"]) == N - skip and len(by_phase["shadow"]) == skip
    assert len(by_phase["budget"]) + len(by_phase["first"]) <= N


def total(results):
    def count(k):
        return sum(getattr(r, k) for r in results)

    s = count("solved")
    return {
        "n": len(results),
        "solved": s,
        "false": count("false"),
        "calls": count("calls"),
        "input": count("input"),
        "output": count("output"),
        "weighted": count("cost"),
        "generation_s": count("generation") / 1e6,
        "check_s": count("model_checks") / 1e6,
        "feedback_s": count("feedback") / 1e6,
        "local_s": count("local") / 1e6,
        "serial_s": count("elapsed") / 1e6,
        "median_ms": median(r.elapsed / 1000 for r in results) if results else None,
        "calls_per_solve": count("calls") / s if s else None,
        "weighted_per_solve": count("cost") / s if s else None,
        "serial_s_per_solve": count("elapsed") / 1e6 / s if s else None,
    }


def fraction_saved(new, old):
    return 100 * (1 - new / old) if old else None


def penalized(base, new):
    a = base["calls"] * new["solved"] - new["calls"] * base["solved"]
    b = new["false"] * base["solved"] - base["false"] * new["solved"]
    return {"intercept": a, "slope": b, "crossing": a / b if b else None}


def compare(new, base):
    """Paired difference in success and errors, ratio of total resource rates."""
    a, b = map(tuple, (new, base))
    return {
        "solve_pp": 100 * (a[1] - b[1]) / b[0],
        "false_pp": 100 * (a[2] - b[2]) / b[0],
        **{
            k + "_saved_pct": fraction_saved(a[i], b[i])
            for i, k in enumerate(("calls", "weighted", "serial"), 3)
        },
        **{
            k + "_per_solve_saved_pct": fraction_saved(a[i] * b[1], b[i] * a[1])
            if a[1] and b[1]
            else None
            for i, k in enumerate(("calls", "weighted", "serial"), 3)
        },
    }


def contrast(new, base):
    draws = [n.vector() + b.vector() for n, b in zip(new, base, strict=True)]

    def aggregate(records):
        v = tuple(map(sum, zip(*records, strict=True)))
        return compare(v[:6], v[6:])

    point = aggregate(draws)
    rng = random.Random(SEED)
    dist = defaultdict(list)
    for _ in range(DRAWS):
        for k, v in aggregate(rng.choices(draws, k=len(draws))).items():
            if v is not None:
                dist[k].append(v)
    pairs = list(zip(new, base, strict=True))
    report = {
        "wins": sum(n.solved > b.solved for n, b in pairs),
        "losses": sum(n.solved < b.solved for n, b in pairs),
        "penalty": penalized(total(base), total(new)),
    }
    for k, v in point.items():
        d = sorted(dist[k])
        report[k] = dict(
            value=v,
            undefined=DRAWS - len(d),
            ci95=[d[249], d[9749]] if len(d) == DRAWS else None,
        )
    return report


def state(r):
    return "pass" if r.solved else "false" if r.false else "fail"


def result(decisions, labels, size, sealed):
    validate(decisions, labels, size, sealed)

    def policies(grade):
        return {
            key: [
                action(r, l, key, grade) for r, l in zip(decisions, labels, strict=True)
            ]
            for key in MODES
        }

    main = policies("reserved")
    again = policies("recheck")
    reference = [l["reference"]["green"] and l["reference"]["blind"] for l in labels]
    ids = [i for i, r in enumerate(decisions) if not r["model"]]
    retries = [i for i, r in enumerate(decisions) if r["budget"]]
    assert set(ids).isdisjoint(retries)
    skipped = Counter(
        state(main["first"][i]) + "-vs-" + state(main["always"][i]) for i in ids
    )
    spent = Counter(state(main["budget"][i]) for i in retries)
    first = contrast(main["first"], main["always"])
    budget = contrast(main["budget"], main["always"])
    assert sum(spent.values()) == len(retries)
    assert first["wins"] + spent["pass"] == budget["wins"]
    assert first["losses"] == budget["losses"]
    assert first["wins"] == skipped["pass-vs-fail"] + skipped["pass-vs-false"]
    assert first["losses"] == skipped["false-vs-pass"]
    primary = first["calls_per_solve_saved_pct"]["ci95"]
    obs = [r["search"] for r in decisions]

    def elapsed(phase):
        t = sealed["receipts"][phase]
        return None if t["resumed"] else (t["end_ns"] - t["start_ns"]) / 1e9

    return {
        "size": size,
        "receipts": {
            p: {"calls": sealed["receipts"][p]["calls"], "wall_s": elapsed(p)}
            for p in PHASES
        },
        "startup": sealed["receipts"]["startup"],
        "local": {
            "worker_s": sum(us(q["wall_ms"]) for q in obs) / 1e6,
            "visible_executions": sum(q["runs"] for q in obs),
            "examined": sum(q["examined"] for q in obs),
            "empty": sum(q["n"] == 0 for q in obs),
            "unique": sum(q["n"] == 1 for q in obs),
            "multiple": sum(q["n"] > 1 for q in obs),
            "outer_timeouts": sum(q["worker_timeout"] for q in obs),
            "aborted": sum(q["aborted"] for q in obs),
            "inner_timeouts": sum(q["timeouts"] for q in obs),
            "confirmed_attempts": sum(bool(r["confirm"]) for r in decisions),
        },
        "phase_stops": {
            p: Counter(r[p]["call"]["stop"] for r in decisions if r[p])
            for p in ("model", "budget", "shadow")
        },
        "skipped": skipped,
        "budget_outcomes": spent,
        "always_on_skipped": total([main["always"][i] for i in ids]),
        "first_on_skipped": total([main["first"][i] for i in ids]),
        "policies": {k: total(v) for k, v in main.items()},
        "paired": {"first": first, "budget": budget},
        "criterion": bool(
            primary and primary[0] > 0 and first["wins"] >= first["losses"]
        ),
        "long": {
            k: dict(
                solved=sum(r.solved for r in again[k]),
                false=sum(r.false for r in again[k]),
                changes=sum(
                    r.solved != s.solved for r, s in zip(v, again[k], strict=True)
                ),
            )
            for k, v in main.items()
        },
        "reference": {
            "joint": sum(reference),
            "conditional": {
                k: total([r for r, keep in zip(v, reference, strict=True) if keep])
                for k, v in main.items()
            },
        },
    }


def load(size):
    for item in (HERE / "frozen.sha256").read_text().splitlines():
        expected, name = item.split()
        assert file_digest(HERE / name) == expected, name
    manifest = json.loads((HERE / "membership.json").read_text())
    seals = json.loads((HERE / "choices.json").read_text())
    raw = {s: rows(HERE / f"decisions-{s}.jsonl") for s in ("7", "4")}
    labels = rows(HERE / "grades.jsonl")
    assert sum(l["n"] for l in labels) == manifest["reserved"]
    assert len({m[1] for m in manifest["items"]}) == N
    for left, right, l in zip(*raw.values(), labels, strict=True):
        assert all(left[k] == right[k] for k in ("id", "search", "confirm"))
        expect = {
            v["sha"]
            for r in (left, right)
            for k in ("model", "budget", "shadow", "confirm")
            if (v := r[k]) and v["sha"] is not None
        }
        assert set(l["reserved"]) == set(l["recheck"]) == expect
    return result(raw[size], labels, size, seals[size])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("size", choices=("7", "4"))
    print(json.dumps(load(p.parse_args().size), sort_keys=True, indent=2))
