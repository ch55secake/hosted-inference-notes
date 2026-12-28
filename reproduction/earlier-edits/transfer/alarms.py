"""Separate visible features from held-out annotations and grades."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import fsum, log1p

from evidence import prefix
from model import auc, fit, predict
from query import probable

WORD = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]{3,60}")
FILE = re.compile(
    r"(?<![a-zA-Z0-9_.-])([a-zA-Z0-9_+-][a-zA-Z0-9_.+-]{0,100}\.[a-zA-Z0-9]{1,8})(?![a-zA-Z0-9_.-])"
)
NAMES = [
    "log_call",
    "log_inspection",
    "log_seen",
    "log_last",
    "view",
    "search",
    "prose",
    "previous_view",
    "previous_pure",
    "novel",
    "overlap",
    "named",
    "ever_named",
    "log_question",
]
LABELS = ("matching", "next")
BASIS = dict(constant=0, time=2, full=len(NAMES))


def words(s):
    return set(
        t.lower()
        for t in WORD.findall(s)
        if "_" in t or any(c.isupper() for c in t) or len(t) > 6
    )


def features(issue, sequence):
    """Only prefix data enter this generator. The consumer decides when to stop."""
    question = words(issue)
    mentioned = set(FILE.findall(issue))
    seen = set()
    count = 0
    prior = None
    called = False
    for pos, q in enumerate(sequence, 1):
        receipt = q.result if q.full and q.matched and q.passed else ""
        rows = {r.strip() for r in receipt.split("\n") if len(r.strip()) >= 8}
        novel = len(rows - seen) / max(1, len(rows))
        seen.update(rows)
        named = bool(mentioned.intersection(FILE.findall(q.command + "\n" + receipt)))
        called |= named
        if q.lookup:
            count += 1
            overlap = len(question & words(receipt)) / max(1, len(question))
            x = (
                log1p(pos),
                log1p(count),
                log1p(len(seen)),
                log1p(len(rows)),
                q.kind == "view",
                q.kind == "search",
                q.prose,
                bool(prior and prior.kind == "view"),
                bool(prior and prior.lookup),
                novel,
                overlap,
                named,
                called,
                log1p(len(issue)),
            )
            assert len(x) == len(NAMES)
            yield pos, tuple(map(float, x))
        prior = q


@dataclass(frozen=True, slots=True)
class Event:
    at: int
    x: tuple
    next: bool
    matching: bool
    later: int


@dataclass(frozen=True, slots=True)
class Attempt:
    arm: str
    eligible: bool
    solved: bool
    task: str
    project: str
    n: int
    events: tuple

    def usable(self, what):
        return what == "next" or self.eligible


def make(key, question, sequence, stop, values, eligible, solved, task, project):
    rows = list(features(question, sequence[:stop]))
    assert [i for i, x in rows] == prefix(sequence, stop)[0]
    seq = tuple(
        Event(
            i,
            x,
            probable(sequence[i]),
            eligible and values.complete is not None and values.complete <= i,
            len(rows) - j - 1,
        )
        for j, (i, x) in enumerate(rows)
    )
    return Attempt(key[0], eligible, solved, task, project, len(sequence), seq)


def train(data):
    out = {}
    for label in LABELS:
        active = [r for r in data if r.events and r.usable(label)]
        points = [
            (q.x, getattr(q, label), 1 / len(v.events))
            for v in active
            for q in v.events
        ]
        out[label] = {name: fit(points, d) for name, d in BASIS.items()}
    return out


def ppm(x):
    return round(1_000_000 * x)


def metrics(data, label, models):
    active = [r for r in data if r.events and r.usable(label)]
    examples = [
        (r, q, getattr(q, label), 1 / len(r.events)) for r in active for q in r.events
    ]
    z = Counter(
        attempts=len(active),
        tasks=len(set(v.task for v in active)),
        projects=len(set(v.project for v in active)),
        positive_tasks=len(set(r.task for r, q, y, w in examples if y)),
        positive_projects=len(set(r.project for r, q, y, w in examples if y)),
        examples=len(examples),
        positive=sum(y for r, q, y, w in examples),
        rate_ppm=ppm(fsum(w * y for r, q, y, w in examples) / len(active)),
    )
    per = defaultdict(lambda: defaultdict(float))
    for name, model in models[label].items():
        scores = []
        for r, q, y, w in examples:
            p = predict(model, q.x)
            scores.append((p, y, w))
            per[r.project][name] += w * (y - p) ** 2
            if name == "constant":
                per[r.project]["n"] += w
        s = auc(scores)
        if s is not None:
            z[name + "_auc_ppm"] = ppm(s)
        z[name + "_brier_ppm"] = ppm(
            fsum(w * (p - y) ** 2 for p, y, w in scores) / len(active)
        )
        z[name + "_mean_ppm"] = ppm(fsum(w * p for p, y, w in scores) / len(active))
    for name in ("constant", "time"):
        gaps = [(f[name] - f["full"]) for f in per.values()]
        tot = fsum(gaps)
        scores = [
            (tot - g) / (len(active) - f["n"])
            for g, f in zip(gaps, per.values(), strict=True)
            if len(active) > f["n"] + 1e-6
        ]
        if scores:
            z.update(
                {
                    name + "_omit_min_ppm": ppm(min(scores)),
                    name + "_omit_max_ppm": ppm(max(scores)),
                    name + "_better_projects": sum(g > 0 for g in gaps),
                }
            )
    return z


def choices(r, models):
    for i in (1, 2, 4):
        yield "at" + str(i), r.events[i - 1] if len(r.events) >= i else None
    for model in ("time", "full"):
        ps = [predict(models["matching"][model], e.x) for e in r.events]
        for k in (25, 50, 75):
            yield (
                model + str(k),
                next(
                    (e for p, e in zip(ps, r.events, strict=True) if p >= k / 100), None
                ),
            )
    yield "oracle", next((e for e in r.events if e.matching and e.later), None)


def alarms(data, models):
    summary = defaultdict(Counter)
    for r in data:
        for tag, q in choices(r, models):
            c = summary[tag]
            c.update(
                total=1,
                calls=r.n,
                active=bool(r.events),
                available=r.eligible,
                active_known=r.eligible and bool(r.events),
                solved_calls=r.n if r.solved else 0,
            )
            if q is None:
                continue
            c.update(
                alarm=1,
                known=r.eligible,
                unknown=not r.eligible,
                immediate=q.next,
                later=q.later,
                ever=bool(q.later),
                hit=q.matching,
                useful=q.matching and q.later > 0,
                solved_hit=r.solved and q.matching,
                gain=q.later if q.matching else 0,
                solved_gain=q.later if r.solved and q.matching else 0,
            )
    for c in summary.values():
        c["duplicate"] = c["gain"] - c["alarm"]
        c["promote"] = c["duplicate"] + c["hit"]
        c["promote_known"] = c["promote"] + c["unknown"]
        assert c["useful"] <= c["hit"] <= c["known"] <= c["alarm"]
    return summary


def assess(rows, models):
    return {
        m: {
            "alarms": alarms(d, models),
            **{label: metrics(d, label, models) for label in LABELS},
        }
        for m in ("opus", "sol", "pooled")
        if (d := [r for r in rows if m == "pooled" or m == r.arm])
    }
