"""Independent audit of public route logic, prices and primary bootstrap.

This script deliberately does not import the selector or either study's estimator.
It reads no task source, model reply text, database or executable benchmark.
"""

import json
import math
import random
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATE = HERE.parent / "research-gate"
RULES = (
    "always",
    "unique",
    "two",
    "guard",
    "stable",
    "all",
    "probe",
    "nonempty",
    "first",
)


def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def routes(row):
    """Yield policy, use of the first spelling and total local microseconds."""
    s, p, c, deleted = (row[k] for k in ("search", "probe", "confirm", "drop"))
    n = s["n"]
    clean = n > 0 and not any([s["timeouts"], s["aborted"], s["outer"]])
    assert (c is not None) == clean
    stable = first = nonempty = agree = False
    if clean and n > 1:
        assert len(deleted) == 4
        nonempty = all(
            d["n"] and not d["timeouts"] and not d["aborted"] and not d["outer"]
            for d in deleted
        )
        first = nonempty and {s["sha"]} == {d["sha"] for d in deleted}
        stable = first and {n} == {d["n"] for d in deleted}
        agree = (
            not p["outer"]
            and not p["timeouts"]
            and p["classes"] == 1
            and p["n"] == n
            and p["probes"] > 0
        )
    for k in RULES:
        cost = 0 if k == "always" else s["wall_us"]
        eligible = False
        if clean and k != "always":
            if n == 1:
                eligible = True
            else:
                eligible = {
                    "unique": False,
                    "guard": n == 2 or stable,
                    "two": n == 2,
                    "all": True,
                    "stable": stable,
                    "nonempty": n == 2 or nonempty,
                    "first": n == 2 or first,
                    "probe": agree,
                }[k]
                if k == "stable" or (n > 2 and k in ("guard", "first", "nonempty")):
                    cost += sum(d["wall_us"] for d in deleted)
                if k == "probe":
                    cost += p["wall_us"]
        if eligible:
            cost += c["wall_us"]
        local = eligible and c["green"] and c["same"]
        assert local == (k in row["skip"])
        yield k, local, cost


def outcome(pick, grades, audit):
    if not pick["green"]:
        return "unresolved"
    record = grades[audit][pick["sha"]]
    return "solved" if record["blind"] and record["pack"] else "false"


def recount(choice, ledger, reference, addition):
    grades = {k: dict(reference[k]) for k in ("reserved", "recheck")}
    if addition:
        assert addition["sha"] == choice["confirm"]["sha"]
        for stage, existing in grades.items():
            prior = existing.setdefault(addition["sha"], addition[stage])
            assert prior == addition[stage]
    records = {}
    for k, local, t in routes(choice):
        values = Counter(local_us=t, serial_us=t)
        pick = choice["confirm"] if local else ledger["shadow"] or ledger["model"]
        if not local:
            a = pick["call"]
            gen = round(a["ms"] * 1000)
            check = round(pick["check_ms"] * 1000)
            values.update(
                calls=1,
                prompt=a["input"],
                output=a["output"],
                weighted=a["input"] + 4 * a["output"],
                generation_us=gen,
                model_check_us=check,
                serial_us=gen + check,
                lengths=int(a["stop"] == "length"),
            )
        current = outcome(pick, grades, "reserved")
        again = outcome(pick, grades, "recheck")
        values[current] += 1
        values["again_" + again] += 1
        values["changes"] += int(again != current)
        records[k] = values
    return records


def check_bootstrap(data, expected):
    """Invert the savings expression using calls saved, wins and losses."""
    population = []
    for rec in data:
        old, new = rec["unique"], rec["guard"]
        population.append(
            (
                old["calls"],
                old["solved"],
                old["calls"] - new["calls"],
                new["solved"] - old["solved"],
            )
        )

    def saving(group):
        c, s, k, g = map(sum, zip(*group, strict=True))
        if not (c and s and s + g):
            return None
        return 100 * (k * s + c * g) / (c * (s + g))

    estimate = saving(population)
    assert math.isclose(estimate, expected["value"], abs_tol=1e-10)
    rng = random.Random(261224)
    estimates = [
        saving(rng.choices(population, k=len(population))) for _ in range(10_000)
    ]
    assert estimates.count(None) == expected["undefined"]
    if not expected["undefined"]:
        estimates.sort()
        for a, b in zip(
            [estimates[249], estimates[9749]], expected["ci95"], strict=True
        ):
            assert math.isclose(a, b, abs_tol=1e-10)
    else:
        assert expected["ci95"] is None


def main():
    fixed = lines(HERE / "choices.jsonl")
    original = lines(GATE / "grades.jsonl")
    rows = lines(HERE / "additions.jsonl")
    assert [r["id"] for r in rows] == [
        c["id"] for c in fixed if "all" in c["skip"] and "unique" not in c["skip"]
    ]
    extras = {r["id"]: r for r in rows}
    rows = lines(HERE / "switches.jsonl")
    assert [r["id"] for r in rows] == [c["id"] for c in fixed if "all" in c["skip"]]
    checks = {r["id"]: r for r in rows}
    assert len(fixed) == 384
    expected = json.loads((HERE / "results.json").read_text())
    assert len(checks) == sum("all" in c["skip"] for c in fixed)
    for size in ("7", "4"):
        previous = lines(GATE / f"decisions-{size}.jsonl")
        tables = expected["models"][size]
        data = []
        for c, m, o in zip(fixed, previous, original, strict=True):
            key = c["id"]
            assert key == m["id"] == o["id"]
            values = recount(c, m, o, extras.get(key))
            data.append(values)
            if key in checks:
                item = checks[key]
                assert item["accepted_by"] == c["skip"]
                assert values["always"][item["models"][size]] == 1
                assert values["all"][item["local"]] == 1 and values["all"]["calls"] == 0
        for k in RULES:
            totals = Counter()
            for row in data:
                totals.update(row[k])
            expected_policy = tables["policies"][k]
            for name, value in expected_policy.items():
                if isinstance(value, int):
                    assert totals[name] == value, (k, name)
            for outcome_name in ("solved", "false"):
                assert (
                    totals["again_" + outcome_name]
                    == expected_policy["recheck"][outcome_name]
                )
            assert totals["changes"] == expected_policy["recheck"]["changes"]
        check_bootstrap(
            data, tables["paired"]["guard-vs-unique"]["calls_per_solve_saved_pct"]
        )
    print(
        "Verified nine policies, two model ledgers, both audit lengths and the primary intervals."
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    main()
