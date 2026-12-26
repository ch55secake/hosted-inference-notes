"""Replay the three stopping rules using only released, text-free decisions.

Route on the observed visible results. Only the selected candidate's
reserved status counts. Never assign an outcome to a missing call.
"""

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from random import Random

from route import Proposal, route

HERE = Path(__file__).resolve().parent
RETRY = HERE.parent / "research-retry"
sys.path.insert(0, str(RETRY))

import summarize
from audit_retry import decisions
from cohort import GATE, TRANSFER
from estimate import validate
from online import rows

SEED = 261221
N = 384
DRAWS = 10_000
PLACES = ("base", "late", "early")
METHODS = ("ordinary", "verify", "change", "token", "tree")


@dataclass(frozen=True)
class Action:
    """All times are integral nanoseconds. An unknown retry is a distinct state."""

    status: str
    input: int = 0
    output: int = 0
    model: int = 0
    checks: int = 0
    feedback: int = 0
    original_search: int = 0
    extra: int = 0

    def __post_init__(self):
        assert self.status in {"solved", "false", "failed", "unknown", "abstain"}
        assert all(type(v) is int and v >= 0 for v in list(vars(self).values())[1:])
        assert self.status != "unknown" or self.elapsed == 0

    @property
    def green(self):
        return self.status in {"solved", "false"}

    @property
    def elapsed(self):
        return (
            self.model + self.checks + self.feedback + self.original_search + self.extra
        )


UNKNOWN = Action("unknown")


@dataclass(frozen=True)
class Task:
    key: int
    rewrite: Action
    search: Action
    retries: dict[str, Action]

    def __post_init__(self):
        assert self.rewrite.status in {"solved", "false", "failed"}
        assert self.search.status in {"solved", "false", "abstain"}
        assert not self.rewrite.green or not self.retries
        assert not self.retries or "ordinary" in self.retries
        assert all(
            r.status in {"solved", "false", "failed"} for r in self.retries.values()
        )


@dataclass(frozen=True)
class Case:
    key: int
    steps: tuple[str, ...]
    chosen: str
    cost: Action

    @property
    def solved(self):
        return int(self.cost.status == "solved")

    @property
    def false(self):
        return int(self.cost.status == "false")

    @property
    def missing(self):
        return self.cost.status == "unknown"

    @property
    def calls(self):
        return int("rewrite" in self.steps) + int("retry" in self.steps)

    def vector(self):
        assert not self.missing
        return (
            self.solved,
            self.false,
            self.calls,
            self.cost.elapsed,
            self.cost.input + 4 * self.cost.output,
        )


def select(task, where, method):
    """The last call never controls branching, even if unobserved."""
    options = {"rewrite": task.rewrite, "search": task.search}
    if method is not None and not task.rewrite.green:
        if method not in task.retries and (method != "ordinary" or task.retries):
            raise ValueError("Missing comparison arm")
        options["retry"] = task.retries.get(method, UNKNOWN)

    def offer(step):
        action = options[step]
        return Proposal(step, action.green)

    result = route(
        where,
        rewrite=lambda: offer("rewrite"),
        search=lambda: offer("search") if task.search.green else None,
        retry=(lambda _: offer("retry")) if method is not None else None,
    )
    selected = result.selection.value
    source = options[selected]
    assert selected in result.steps and source.status != "abstain"
    assert result.selection.passed == source.green
    # Never expose partial request costs as totals for a missing path.
    if source is UNKNOWN:
        cost = UNKNOWN
    else:
        costs = Counter()
        for name in result.steps:
            for k, v in vars(options[name]).items():
                if k != "status":
                    costs[k] += v
        cost = Action(status=source.status, **costs)
    case = Case(task.key, result.steps, selected, cost)
    assert case.calls == result.calls
    return case


def status(passed, solved):
    assert not solved or passed
    return "solved" if solved else "false" if passed else "failed"


def task_record(row, audit, retry, outcome, stage):
    """Join by task, original reply digest, audit size and role."""
    assert row["id"] == audit["id"]
    assert bool(row["model"]) != bool(row["shadow"])
    model = row["model"] or row["shadow"]
    confirmed = row["confirm"]
    call = model["call"]

    def judged(x):
        if not x["green"]:
            return "failed"
        return status(True, audit[stage][x["sha"]]["blind"])

    ns = summarize.ns
    first = Action(
        judged(model),
        call["input"],
        call["output"],
        ns(call["ms"]),
        ns(model["check_ms"]),
    )
    local = Action(
        judged(confirmed) if row["shadow"] else "abstain",
        original_search=ns(row["search"]["wall_ms"])
        + (ns(confirmed["check_ms"]) if confirmed else 0),
    )
    actions = {}
    assert (retry is None) == (outcome is None)
    if retry is not None:
        assert not model["green"]
        assert row["id"] == retry["id"] == outcome["id"]
        assert audit["n"] == outcome["n"]
        assert call["answer_sha"] == retry["before_sha"]
        assert bool(row["shadow"]) == retry["shadow"]
        for arm, r in summarize.attempts(retry, outcome, stage).items():
            action = Action(
                status(r["green"], r["solved"]),
                r["input"],
                r["output"],
                r["total_ns"],
                r["checks_ns"],
                r["feedback_ns"],
                extra=r["extra_ns"],
            )
            assert action.elapsed == r["serial_ns"]
            actions[arm] = action
    return Task(row["id"], first, local, actions)


def total(cases):
    n = len(cases)
    unknown = sum(v.missing for v in cases)
    report = {
        "starts": n,
        "calls": sum(v.calls for v in cases),
        "retries": sum("retry" in v.steps for v in cases),
        "searches": sum("search" in v.steps for v in cases),
        "missing": unknown,
        "known_solved": sum(v.solved for v in cases),
        "known_false": sum(v.false for v in cases),
        "known_failed": sum(v.cost.status == "failed" for v in cases),
    }
    assert n == unknown + sum(
        report["known_" + k] for k in ("solved", "false", "failed")
    )
    if unknown:
        return report
    for k in (
        "input",
        "output",
        "model",
        "checks",
        "feedback",
        "original_search",
        "extra",
    ):
        suffix = "" if k in ("input", "output") else "_ns"
        report[k + suffix] = sum(getattr(v.cost, k) for v in cases)
    report["weighted"] = report["input"] + 4 * report["output"]
    report["serial_ns"] = sum(v.cost.elapsed for v in cases)
    report["local_ns"] = report["serial_ns"] - report["model_ns"]
    s = report["known_solved"]
    report["calls_per_solve"] = report["calls"] / s if s else None
    report["seconds_per_solve"] = report["serial_ns"] / (1e9 * s) if s else None
    return report


def savings(new, old):
    return 100 * (1 - new / old) if old else None


def measures(flat, n):
    a, f, c, t, w, b, g, d, u, v = flat
    return {
        "solve_change_pp": 100 * (a - b) / n,
        "false_change_pp": 100 * (f - g) / n,
        "calls_saved_pct": savings(c, d),
        "serial_saved_pct": savings(t, u),
        "calls_per_solve_saved_pct": savings(c * b, d * a) if a and b else None,
        "serial_per_solve_saved_pct": savings(t * b, u * a) if a and b else None,
        "weighted_per_solve_saved_pct": savings(w * b, v * a) if a and b else None,
    }


def changes(pairs):
    gains = sum(x.solved > y.solved for x, y in pairs)
    losses = sum(x.solved < y.solved for x, y in pairs)
    added = sum(x.false - y.false for x, y in pairs)
    return {
        "gains": gains,
        "losses": losses,
        "more_false": added,
        "penalty_per_extra_false": (gains - losses) / added
        if gains > losses and added > 0
        else None,
    }


def paired(new, old, draws=DRAWS):
    pairs = list(zip(new, old, strict=True))
    assert all(x.key == y.key and not (x.missing or y.missing) for x, y in pairs)
    vectors = [x.vector() + y.vector() for x, y in pairs]
    n = len(pairs)

    def one(data):
        return measures(tuple(map(sum, zip(*data, strict=True))), n)

    point = one(vectors)
    samples = {k: [] for k in point}
    rng = Random(SEED)
    for _ in range(draws):
        for k, value in one(rng.choices(vectors, k=n)).items():
            if value is not None:
                samples[k].append(value)
    report = changes(pairs)
    assert draws >= 40 and draws % 40 == 0
    for k, v in point.items():
        d = sorted(samples[k])
        report[k] = {
            "value": v,
            "undefined": draws - len(d),
            "ci95": [d[draws // 40 - 1], d[39 * draws // 40 - 1]]
            if len(d) == draws
            else None,
        }
    return report


def bounds(b, l, cb, cl, displaced, shared):
    """Sharp finite-sample extrema for arbitrary unknown binary solves."""
    assert min(b, l, cb, cl, displaced, shared) >= 0
    diff = [l - b - displaced, l - b]
    pct = None
    if b and l and cb:
        corners = [
            savings(cl * (b + x + y), cb * (l + y))
            for x in (0, displaced)
            for y in (0, shared)
        ]
        pct = [min(corners), max(corners)]
    return {"solve_change": diff, "calls_per_solve_saved_pct": pct}


def extra_calls(first, with_retry):
    additional = with_retry["calls"] - first["calls"]
    assert additional == with_retry["retries"]
    assert with_retry["known_solved"] >= first["known_solved"]
    assert with_retry["known_false"] >= first["known_false"]
    extra = with_retry["known_solved"] - first["known_solved"]
    return {
        "calls": additional,
        "new_solves_min": extra,
        "new_solves_max": extra + with_retry["missing"],
        "known_extra_false": with_retry["known_false"] - first["known_false"],
        "calls_per_new_solve": additional / extra
        if extra and not with_retry["missing"]
        else None,
    }


def placements(tasks, arm):
    return {p: [select(t, p, arm) for t in tasks] for p in PLACES}


def identities(tasks, cases):
    """Verify the per-task equalities, including shared unmeasured retries."""
    transitions = Counter()
    displaced = shared = 0
    intersection = failed_local = passed = confirmed = 0
    saved_rewrite = added_search = 0
    late_net = early_net = 0
    differences = []
    early_late = []
    late_base = []
    for t, b, l, e in zip(tasks, *(cases[p] for p in PLACES), strict=True):
        a, hit = t.rewrite.green, t.search.green
        assert b.key == l.key == e.key == t.key
        assert b.calls == 1 + int(not a)
        assert b.calls - l.calls == int(not a and hit)
        assert l.calls - e.calls == int(hit)
        assert (l.chosen != e.chosen) == (a and hit)
        assert (b.chosen != l.chosen) == (not a and hit)
        assert l.missing == e.missing == (b.missing and not hit)
        if l.chosen == e.chosen:
            assert e.cost.status == l.cost.status
        if b.chosen == l.chosen:
            assert b.cost.status == l.cost.status
        assert (e.solved - l.solved) == -(e.false - l.false)
        if b.missing:
            shared += int(not hit)
            displaced += int(hit)
        passed += int(a)
        confirmed += int(hit)
        intersection += int(a and hit)
        failed_local += int(not a and hit)
        saved_rewrite += t.rewrite.elapsed * hit
        added_search += t.search.elapsed * a
        if a and hit:
            transitions["early_" + e.cost.status + "_late_" + l.cost.status] += 1
            early_late.append((e, l))
        if hit and not a:
            transitions["late_" + l.cost.status + "_base_" + b.cost.status] += 1
            late_base.append((l, b))
        if not l.missing:
            assert (
                l.cost.elapsed - e.cost.elapsed
                == t.rewrite.elapsed * hit - t.search.elapsed * a
            )
            late_net += l.cost.elapsed
            early_net += e.cost.elapsed
        else:
            assert not (a or hit)
        if e.cost.status != l.cost.status or l.cost.status != b.cost.status:
            differences.append([t.key, b.cost.status, l.cost.status, e.cost.status])
    assert late_net - early_net == saved_rewrite - added_search
    assert intersection + failed_local == confirmed
    return {
        "first_pass": passed,
        "local": confirmed,
        "first_pass_and_local": intersection,
        "first_failure_and_local": failed_local,
        "missing_displaced": displaced,
        "missing_shared": shared,
        "early_vs_late": changes(early_late),
        "late_vs_base": changes(late_base) if not displaced else None,
        "avoided_first_and_check_ns": saved_rewrite,
        "extra_search_ns": added_search,
        "early_time_saved_ns": saved_rewrite - added_search,
        "transitions": transitions,
        "differences_in_base_late_early_order": differences,
    }


def report(tasks, variants, draws=DRAWS, intervals=True):
    assert len(tasks) == len({t.key for t in tasks})
    ordinary = placements(tasks, "ordinary")
    stop = placements(tasks, None)
    stats = identities(tasks, ordinary)
    tables = {p: total(ordinary[p]) for p in PLACES}
    no_retry = {p: total(stop[p]) for p in PLACES}
    b, l, e = (tables[p] for p in PLACES)
    assert l["missing"] == e["missing"] == stats["missing_shared"]
    assert b["missing"] == l["missing"] + stats["missing_displaced"]
    assert e["known_solved"] - l["known_solved"] == l["known_false"] - e["known_false"]
    finite = bounds(
        b["known_solved"],
        l["known_solved"],
        b["calls"],
        l["calls"],
        stats["missing_displaced"],
        stats["missing_shared"],
    )
    result = {
        "ordinary": tables,
        "stop": no_retry,
        "cost_of_retry": {p: extra_calls(no_retry[p], tables[p]) for p in PLACES},
        "identities": stats,
        "late_vs_base_bounds": finite,
        "early_vs_late_bounds": bounds(
            l["known_solved"],
            e["known_solved"],
            l["calls"],
            e["calls"],
            0,
            stats["missing_shared"],
        ),
    }
    if intervals:
        result["stop_paired"] = {
            p + "_vs_" + q: paired(stop[p], stop[q], draws)
            for p, q in (("late", "base"), ("early", "late"), ("early", "base"))
        }
    if b["missing"]:
        assert not variants
        return result

    # A complete data set must collapse both bounds to the direct estimates.
    assert finite["solve_change"] == [l["known_solved"] - b["known_solved"]] * 2
    if intervals:
        tests = {}
        for p, q in (("late", "base"), ("early", "late"), ("early", "base")):
            tests[p + "_vs_" + q] = paired(ordinary[p], ordinary[q], draws)
        result["paired"] = tests
        main = tests["late_vs_base"]
        saving = main["calls_per_solve_saved_pct"]
        for p in ("late_vs_base", "early_vs_late"):
            estimate = tests[p]["calls_per_solve_saved_pct"]["value"]
            if estimate is not None:
                assert (
                    result[p + "_bounds"]["calls_per_solve_saved_pct"] == [estimate] * 2
                )
        assert main["gains"] == stats["late_vs_base"]["gains"]
        assert main["losses"] == stats["late_vs_base"]["losses"]
        result["criterion"] = bool(
            saving["ci95"] and saving["ci95"][0] > 0 and main["gains"] >= main["losses"]
        )
    if variants:
        extra = {}
        for arm in METHODS[1:]:
            selected = placements(tasks, arm)
            extra[arm] = {}
            for place in PLACES:
                v, ref = selected[place], ordinary[place]
                assert all(x.steps == y.steps for x, y in zip(v, ref, strict=True))
                details = {"total": total(v)}
                details["vs_ordinary"] = (
                    paired(v, ref, draws)
                    if intervals
                    else changes(list(zip(v, ref, strict=True)))
                )
                extra[arm][place] = details
            assert (
                extra[arm]["early"]["total"]["known_solved"]
                - extra[arm]["late"]["total"]["known_solved"]
                == e["known_solved"] - l["known_solved"]
            )
        result["other_feedback"] = extra
    return result


def read_sample(size):
    assert size in ("7", "4")
    initial = rows(GATE / f"decisions-{size}.jsonl")
    grades = rows(GATE / "grades.jsonl")
    seal = json.loads((GATE / "choices.json").read_text())[size]
    validate(initial, grades, size, seal)
    second = decisions(size)
    audits = rows(RETRY / f"grades-{size}.jsonl")
    lookup = {}
    mismatch = []
    for r, g in zip(second, audits, strict=True):
        assert r["id"] == g["id"] and r["id"] not in lookup
        lookup[r["id"]] = (r, g)
        arms = summarize.index(r)
        if not summarize.same(arms["verify"], arms["ordinary"]):
            mismatch.append(r["id"])
    failed = {r["id"] for r in initial if not (r["model"] or r["shadow"])["green"]}
    assert set(lookup) <= failed
    assert len(lookup) == (len(failed) if size == "7" else min(TRANSFER, len(failed)))
    assert len(initial) == len(grades) == N

    def build(stage):
        return [
            task_record(r, g, *lookup.get(r["id"], (None, None)), stage)
            for r, g in zip(initial, grades, strict=True)
        ]

    sample = build("reserved")
    longer = build("recheck")
    main = report(sample, size == "7")
    long = report(longer, size == "7", intervals=False)
    return {
        "size": size,
        "observed_retries": len(second),
        "verification_disagreements": mismatch,
        "reserved": main,
        "recheck": long,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("size", choices=("7", "4"))
    if not __debug__:
        parser.error("Enable assertions")
    print(
        json.dumps(
            read_sample(parser.parse_args().size),
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
    )
