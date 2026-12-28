"""Recompute comparison tables from measurements without sessions, model calls, or Git."""

from collections import Counter, defaultdict
from pathlib import Path
import json, math, sys

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "results"
CAPS = (2048, 4096, 8192)
RULES = ("branch", "primary", "all", "balanced", "flat", "plain", "issue", "ranges", "near")
MODES = ("bare", "three", "grow", "marker")


def get(name):
    return json.loads((DATA / (name + ".json")).read_bytes())


def rate(a, b):
    return round(100 * a / b, 4) if b else None


def total(rows):
    merged = Counter()
    for row in rows:
        merged.update(row)
    return dict(merged)


def public():
    p = get("panel")
    bank = get("bank")
    anchors = get("anchors")
    stress = get("challenges")
    other = get("existing")
    assert len(p) == 24 and set(p) == set(bank) == set(anchors)
    assert len(stress) == 11 and len(other["other"]) == 12
    assert {"P01"} | set(other["other"]) | set(stress) == set(p)
    cases = {}
    stage = defaultdict(Counter)
    languages = defaultdict(Counter)
    program = defaultdict(lambda: defaultdict(Counter))
    plans = defaultdict(Counter)
    for k, r in p.items():
        y = bank[k]
        q = anchors[k]
        z = r["observations"]
        assert z["stock"] == z["primary"] and z["before"] < z["primary"]
        assert "trial" in q or r["stage"] == "none"
        assert {w["arm"] for w in y["patches"]} == set(q) - {"trial"}
        assert r["rounds"] == len(r["native"]) == len(y["native_units"])
        n = r["rounds"]
        total0 = r["full"]
        a = r["stage"] == "first"
        b = r["stage"] == "extension"
        miss = not (a or b)
        assert total0 >= n + 2 and (miss == (r["changes"] == 0))
        main = z["primary"] == z["trial"]
        if k in stress:
            c = stress[k]
            assert all(set(v) <= {"0", "1"} and len(v) == 12 for v in c.values())
            assert "0" in c["before"] and c["upstream"] == c["stock"] == "1" * 12
            extra = c["trial"] == "1" * 12
        else:
            assert z["secondary"] == z["stock_extra"]
            extra = z["secondary"] == z["trial_extra"]
            if k == "P01":
                g = other["glob"]
                assert g["observations"] == sum(r0["total"] for r0 in g["groups"].values()) == 3394
                assert z["trial_extra"] == sum(
                    r0["agrees_with_rule"] for r0 in g["groups"].values()
                )
                assert g["rule_disagreements"] == 1
            else:
                assert z["trial_extra"] == other["other"][k].count("1")
        if not miss:
            assert q["trial"]["whole"] == q["trial"]["native"] and q["trial"]["whole"] <= 2
            assert "branch" in q["trial"]["matches"]["8192"]
            assert a == (q["trial"]["whole"] == 1)
        orig = next(t["all"]["native"] for t in y["patches"] if t["arm"] == "stock")
        direct = min(
            t["all"]["native"] or 999 for t in y["patches"] if not t["arm"].startswith("resume-")
        )
        early = min(t["all"]["native"] or 999 for t in y["patches"])
        fair = min(t["native"] or 999 for name, t in q.items() if name != "trial")
        assert fair == early <= direct == orig <= n
        assert [t["arm"] for t in y["patches"] if t["secondary"] == False] == []
        assert q["stock"]["both"] == orig
        for label, series in [
            ("stock", [q["stock"]]),
            ("historical", [w for a0, w in q.items() if a0 != "trial"]),
        ]:
            assert all(
                t["native"] == 0 or t["both"] == 0 or t["native"] <= t["both"] for t in series
            )
        first_bytes = r["native"][0]["size"]
        orig_bytes = sum(t["size"] for t in r["native"])
        first_units = y["native_units"][0]
        orig_units = sum(y["native_units"])
        body = r["packets"]["8192"]["branch"]["size"]
        charge = body + r["plan_bytes"]
        charge_units = y["packet_units"] + y["plan_units"]
        full = Counter(
            issues=1,
            full=total0,
            rounds=n,
            tools=sum(v["calls"] for v in r["native"]),
            early=int(a),
            early_long=int(a and n > 1),
            long=int(n > 1),
            edited=int(not miss),
            primary=int(main),
            stricter=int(main and extra),
            changes=r["changes"],
            fallback=r["fallback"],
            triggered=int(bool(r["fallback"])),
            same_packet=int(y["exact_no_fallback"]),
            same_patch=int(r["same_patch"]),
            submitted=z["trial"],
            stock=z["stock"],
            original=z["before"],
            old_first=int(orig == 1),
            bank_first=int(early == 1),
            old_suffix=n - orig,
            bank_suffix=n - early,
            omitted_if_first=(n - 1) * int(a),
            omitted_if_extra=(n - 1) * int(b),
            program_bytes=body,
            plan_bytes=r["plan_bytes"],
            program_units=y["packet_units"],
            plan_units=y["plan_units"],
            stock_bytes=orig_bytes,
            first_bytes=first_bytes,
            stock_units=orig_units,
            first_units=first_units,
            first_only_grep=int(a and not y["stage1_read"] and y["stage1_grep"] > 0),
            distinct=len({x["variant"] for x in y["patches"]}),
            patches=len(y["patches"]),
            extra_probed=sum(x["secondary"] is not None for x in y["patches"]),
        )
        stage[r["stage"]].update(full)
        languages[r["language"]].update(full)
        cases[k] = dict(
            language=r["language"],
            stage=r["stage"],
            passed=main,
            extra=extra,
            full=total0,
            rounds=n,
            first=orig,
            bank=early,
            strict=main and extra,
            chosen=q.get("trial", {}).get("whole", 0),
            bytes=body,
        )
        for cap in CAPS:
            packets = r["packets"][str(cap)]
            for policy in RULES:
                w = packets[policy]
                t = r["targets"]
                assert 0 <= w["size"] <= cap and all(r["native"][0][x] <= w[x] <= t[x] for x in t)
                orig_ok = w["stock"] == t["stock"]
                stockok = any(
                    d["arm"] == "stock" and policy in d["all"]["matches"][str(cap)]
                    for d in y["patches"]
                )
                assert stockok == orig_ok
                any_ok = any(policy in d["all"]["matches"][str(cap)] for d in y["patches"])
                first_set = any(
                    policy in d["all"]["matches"][str(cap)]
                    for d in y["patches"]
                    if not d["arm"].startswith("resume-")
                )
                any_fair = any(
                    policy in f["matches"][str(cap)] for name, f in q.items() if name != "trial"
                )
                assert orig_ok <= first_set <= any_ok <= any_fair
                program[str(cap)][policy].update(
                    cases=1,
                    bytes=w["size"],
                    stock_rows=w["stock"],
                    stock=int(orig_ok),
                    stock_one=int(policy in q["stock"]["matches"][str(cap)]),
                    any=int(any_ok),
                    any_one=int(any_fair),
                    original_arms=int(first_set),
                    removed=int(bool(t["deleted"]) and w["deleted"] == t["deleted"]),
                    chosen=int(bool(t["chosen"]) and w["chosen"] == t["chosen"]),
                    chosen_rows=w["chosen"],
                )
        for label, rounds, size, units in [
            ("stock", n, orig_bytes, orig_units),
            ("first", 1, first_bytes, first_units),
            (
                "two_native",
                min(n, 2),
                sum(t["size"] for t in r["native"][:2]),
                sum(y["native_units"][:2]),
            ),
            (
                "first_or_resume",
                1 if a else n,
                first_bytes if a else orig_bytes,
                first_units if a else orig_units,
            ),
            ("bundle_only", 1, first_bytes + charge, first_units + charge_units),
            (
                "upfront",
                n if miss else 1,
                (orig_bytes if miss else first_bytes) + charge,
                (orig_units if miss else first_units) + charge_units,
            ),
            (
                "staged",
                (n if miss else 1) + int(not a),
                (orig_bytes if miss else first_bytes) + (0 if a else charge),
                (orig_units if miss else first_units) + (0 if a else charge_units),
            ),
            (
                "oracle",
                1 if main and extra else n,
                (first_bytes if main and extra else orig_bytes) + charge,
                (first_units if main and extra else orig_units) + charge_units,
            ),
        ]:
            plans[label].update(rounds=rounds, steps=total0 - n + rounds, bytes=size, units=units)
    pooled = total(stage.values())
    assert pooled == total(languages.values())
    assert (pooled["full"], pooled["rounds"], pooled["tools"], pooled["changes"]) == (
        119,
        59,
        176,
        57,
    )
    assert (pooled["primary"], pooled["stricter"], pooled["patches"], pooled["distinct"]) == (
        23,
        22,
        153,
        92,
    )
    return dict(
        cases=cases, language=languages, stage=stage, all=pooled, cost=plans, methods=program
    )


def field():
    frame = get("runs")
    edge = get("edges")
    ages = get("survival")
    hist = get("history")
    paths = get("paths")
    tables = defaultdict(dict)
    for part, x in frame.items():
        base = x["scope"]
        n = base["decisions"]
        for mode in ("native", "tracked", "native_text", "inspect", "inspect_text", "any_shell"):
            c = Counter(x[mode])
            assert n == c["decisions"] and base["sessions"] == c["sessions"]
            assert 0 <= c["cap8192"] <= c["cap32768"] <= c["cap131072"] <= c["after_first"]
            assert c["limit2"] <= c["limit3"] <= c["limit4"] <= c["limit8"] <= c["after_first"]
            assert c["eligible"] - c["runs"] == c["after_first"]
            assert c["runs"] == sum(c[t] for t in ("singletons", "pairs", "triples", "four_plus"))
            if mode in edge[part]:
                z = edge[part][mode]
                assert all(c[k] == z[k] for k in c.keys() & z.keys())
            tables[part][mode] = dict(
                candidate=c["after_first"],
                percent=rate(c["after_first"], n),
                time=rate(c["later_ms"], base["duration_ms"]),
                generation=rate(c["later_generated"], base["generated"]),
            )
        d = Counter(x["exposure"])
        h = Counter(hist[part])
        a = {k: Counter(r) for k, r in ages[part].items()}
        w = Counter(paths[part])
        assert d["following"] == d["tree"] + d["eligible"] + sum(
            x0 for z, x0 in d.items() if z.startswith("skip_")
        )
        assert d["eligible"] == h["eligible"] == a["total"]["post"] == a["total"]["eligible"]
        assert d["eligible_long"] == h["multi"] and d["eligible_spare"] == h["spare"]
        assert d["old_suffix"] == a["none"]["decisions"] == h["old_run_suffix"]
        assert d["old_complete"] == d["old_early"] + d["old_last"]
        assert a["session"]["decisions"] == h["old_session_suffix"]
        assert d["rows"] == h["old_session_n"]
        assert h["spare"] <= x["native"]["after_first"] == w["edges"] == a["all"]["decisions"]
        assert w["literal"] <= w["paths"] <= w["read_only"] <= w["edges"]
        assert w["verified_literal"] <= w["verified"] <= w["stable"] <= w["paths"]
        for left, right in zip(
            ("none", "past5", "past10", "past20", "block", "user", "recent"),
            ("past5", "past10", "past20", "block", "user", "recent", "session"),
        ):
            for key in ("decisions", "windows", "first", "complete", "pre"):
                assert a[left][key] <= a[right][key]
        for cap in CAPS:
            for base in ["old_run", "old_session", "removed_run", "removed_session"]:
                assert (
                    h[base + "_suffix"]
                    <= h[base + "_" + str(cap) + "_suffix"]
                    <= d["eligible_spare"]
                )
    for section in ("scope", "native", "exposure", "tracked", "inspect"):
        for k in (
            "sessions",
            "decisions",
            "eligible",
            "runs",
            "after_first",
            "later_ms",
            "duration_ms",
            "generated",
            "rows",
            "files",
        ):
            assert frame["reserved"][section].get(k, 0) == sum(
                frame[g][section].get(k, 0) for g in ("later", "other")
            )
    assert (
        frame["reserved"]["scope"]["decisions"] == 10468
        and frame["reserved"]["native"]["after_first"] == 382
    )
    external = {}
    for key, d in get("external").items():
        assert d["eligible"] - d["runs"] == d["after_first"]
        assert d["at30"] == 0
        external[key] = rate(d["after_first"], d["decisions"])
    return dict(open=tables, external=external, original_bound=[rate(382, 11077), rate(383, 11077)])


def wiring():
    data = get("client")
    assert sorted((r["width"], r["padding"], r["index"]) for r in data["groups"]) == [
        (n, p, i) for n in (2, 4, 8) for p in (0, 96) for i in range(n)
    ]
    assert (
        sum(x == "rejected" for x in data["negative"].values()) == 11
        and len(data["negative"]) == 12
    )
    stats = defaultdict(lambda: defaultdict(Counter))
    for x in data["groups"]:
        assert x["conditional"]["results"] == x["serial"]["results"] + 2
        assert x["conditional"]["results"] < x["parallel"]["results"]
        assert len({x[t]["patch_bytes"] for t in ("conditional", "serial", "parallel")}) == 1
        for tag, want in [("serial", 4), ("parallel", 3), ("conditional", 3)]:
            z = x[tag]
            assert z["requests"] == len(z["request_body"]) == want and z["bytes"] == sum(
                z["request_body"]
            )
            for g in ("all", str(x["width"]) + "x" + str(x["padding"])):
                stats[g][tag].update(
                    runs=1, requests=want, calls=z["calls"], results=z["results"], bytes=z["bytes"]
                )
    return stats


def controllers():
    sims = get("transfer")
    labs = get("observed")
    locked = get("proposal_placement")
    review = get("flag_checks")
    assert review["bare"] == review["three"] == dict(build=False)
    assert review["grow"] == review["marker"] == dict(build=True, passed=16, total=16)
    table = defaultdict(lambda: defaultdict(Counter))
    seen = {}
    roster = get("bank")
    assert set(roster) == set(sims) == set(labs) and len(locked) == 23
    for k, section in sims.items():
        assert len(section) == len(labs[k])
        for idx, x in section.items():
            ids = sorted(q["arm"] for q in roster[k]["patches"] if str(q["variant"]) == idx)
            assert sorted(x["arms"]) == ids and x["cut"] > 0
            for group in ("earliest", "complete"):
                result = labs[k][idx][group]
                for mode in MODES:
                    rec = x[group][mode]
                    z = result[mode]
                    assert (rec is None) == (z is None)
                    for factor, weight in (("distinct", 1), ("assigned", len(ids))):
                        c = table[group + "_" + factor][mode]
                        c["total"] += weight
                        if rec is None:
                            c["declined"] += weight
                            continue
                        assert rec["size"] == z["bytes"] and x["files"] == z["files"]
                        assert z["same"] == (z["files"] == z["identical"])
                        assert z["trial"] not in seen or seen[z["trial"]] == (k, idx, z)
                        seen[z["trial"]] = (k, idx, z)
                        if z["predicted"]:
                            assert (rec["correct"], rec["files_correct"]) == (
                                z["same"],
                                z["identical"],
                            )
                        for col, value in dict(
                            applied=z["ok"],
                            exact=z["same"],
                            silent=z["ok"] and not z["same"],
                            predicted=z["predicted"],
                            bytes=z["bytes"],
                            units=z["argument_units"],
                            files=z["files"],
                            files_exact=z["identical"],
                            headers=rec["markers"],
                        ).items():
                            c[col] += weight * int(value)
    assert set(seen) == set(range(1, len(seen) + 1))
    for k, z in locked.items():
        for name, q in z.items():
            assert q["guard"] and q["ok"] and q["predicts"] and q["actual"] == q["exact"]
            table["trial"][name].update(
                total=1, applied=1, exact=int(q["exact"]), bytes=q["size"], headers=q["markers"]
            )
    return dict(
        data=table,
        invocations=len(seen),
        reported=sum(r[2]["ok"] for r in seen.values()),
        exact=sum(r[2]["same"] for r in seen.values()),
        predicted=sum(r[2]["predicted"] for r in seen.values()),
    )


def issued():
    data = get("ordinary")
    known = get("bank")
    kept = get("observed")
    totals = defaultdict(Counter)
    tasks = defaultdict(Counter)
    for k, arms in data.items():
        for arm, row in arms.items():
            (identity,) = [str(q["variant"]) for q in known[k]["patches"] if q["arm"] == arm]
            z = kept[k][identity]["earliest"]["grow"]
            assert z["same"] and z["ok"]
            assert row["attempts"] == row["complete"]
            assert row["single"] == (row["attempts"] == 1) == bool(row.get("verified"))
            tab = Counter(
                trials=1,
                attempts=row["attempts"],
                baseline=row["recorded"],
                visible=row["visible"],
                eligible=int(row["single"]),
            )
            if row["single"]:
                assert row["relative"] == row["actual"]
                assert (
                    row["adaptive"]["encoded"] == z["argument_units"]
                    and row["adaptive"]["size"] == z["bytes"]
                )
                for metric in ("size", "plain", "encoded"):
                    a = row["actual"][metric]
                    b = row["adaptive"][metric]
                    tab.update(
                        {
                            metric + "_before": a,
                            metric + "_after": b,
                            metric + "_gain": a - b,
                            metric + "_win": int(a > b),
                            metric + "_loss": int(a < b),
                        }
                    )
            tasks[k].update(tab)
            totals["pooled"].update(tab)
            totals[
                "stock" if arm == "stock" else "resume" if arm.startswith("resume") else "other"
            ].update(tab)
    c = totals["pooled"]
    assert (c["trials"], c["eligible"], c["attempts"], c["plain_gain"]) == (153, 137, 176, 4801)
    rates = [
        rate(c["plain_gain"] - v["plain_gain"], c["baseline"] - v["baseline"])
        for v in tasks.values()
    ]
    return dict(
        arms=totals,
        drop=[min(rates), max(rates)],
        positive=sum(v["plain_gain"] > 0 for v in tasks.values()),
        negative=sum(v["plain_gain"] < 0 for v in tasks.values()),
    )


def large_edits():
    table = get("field_placement")
    base = get("runs")
    bygroup = {}
    for k, data in table.items():
        assert set(data) == {"base", "shown", "align", "full", "recent", "window"}
        h = Counter(data["base"])
        assert (
            h["candidate"] == sum(t for s, t in h.items() if s.startswith("reject_")) + h["ordered"]
        )
        assert h["confirmed"] == h["ordered"] - sum(
            t for s, t in h.items() if s.startswith("fail_")
        )
        assert (
            h["original_bytes"] == h["relative_bytes"]
            and h["original_units"] == h["relative_units"]
        )
        assert h["window"] == base[k]["exposure"]["eligible"] == h["window_confirmed"]
        assert data["full"]["covered"] == h["confirmed"]
        assert data["window"]["covered"] <= data["shown"]["covered"]
        assert data["recent"]["covered"] <= data["shown"]["covered"]
        for name, measure in data.items():
            if name == "base":
                continue
            row = Counter(measure)
            scope = h["window_confirmed"] if name == "window" else h["confirmed"]
            assert row["unavailable"] + row["covered"] == scope
            for mode in MODES:
                assert row[mode + "_disagreed"] == 0
                assert (
                    row[mode + "_different"] + row[mode + "_matched"] + row[mode + "_refused"]
                    == row["covered"]
                )
                assert row[mode + "_different"] <= row[mode + "_wrong_files"] <= row["files"]
                assert 0 <= row[mode + "_shorter"] <= row[mode + "_matched"]
                if row[mode + "_matched"] == row["covered"]:
                    assert row["raw"] - row[mode + "_bytes"] == row[mode + "_net_bytes"]
                    assert row["plain"] - row[mode + "_units"] == row[mode + "_net_units"]
            assert row["grow_matched"] == row["three_matched"] == row["covered"]
            assert row["recovered"] == row["bare_different"]
        q = data["shown"]
        net = q["grow_net_units"]
        bygroup[k] = dict(
            eligible=q["covered"],
            different=q["bare_different"],
            net=net,
            eligible_percent=rate(net, q["plain"]),
            candidate_percent=rate(net, h["candidate_units"]),
            total_percent=rate(net, base[k]["scope"]["generated"]),
        )
    for subset, values in table["reserved"].items():
        assert total([table[s][subset] for s in ("later", "other")]) == values
    assert bygroup["reserved"]["different"] == 101
    return bygroup


def task_groups():
    v = get("transfer")
    failures = {
        k: sum(not row["earliest"]["bare"]["correct"] for row in values.values())
        for k, values in v.items()
    }
    assert sum(failures.values()) == 29
    shown = get("proposal_placement")
    direct = get("native")
    assert set(shown) == set(direct)
    for k, row in direct.items():
        for ctrl, t in [("bare", "bare"), ("context", "three")]:
            assert row[ctrl]["size"] == shown[k][t]["size"]
            assert row[ctrl]["ok"] == shown[k][t]["ok"]
            assert (
                row[ctrl]["same"]
                == shown[k][t]["actual"]
                == (row[ctrl]["files"] == row[ctrl]["matched"])
            )
    return dict(
        issues=sum(bool(x) for x in failures.values()),
        three_largest=sum(sorted(failures.values())[-3:]),
        initial_invocations=sum(2 - int(t["reused"]) for t in direct.values()),
        initial_files=sum(t["bare"]["files"] for t in direct.values()),
        cuts=Counter(r["cut"] for part in v.values() for r in part.values()),
    )


def opening_without_history():
    inputs = get("opening")
    study = get("panel")
    bank = get("bank")
    assert set(inputs) == set(study)
    tab = defaultdict(lambda: defaultdict(Counter))
    for k, record in inputs.items():
        case = study[k]
        assert record["needed"] >= record["base"] == case["native"][0]["positions"]
        assert set(record["methods"]) == {"issue", "branch", "primary", "all"}
        for method, block in record["methods"].items():
            assert method == "issue" or block["plan"] == case["plan_bytes"]
            assert set(map(int, block["blocks"])) == {2048, 4096, 8192, 16384, 32768}
            for cap, packets in block["blocks"].items():
                alone = packets["alone"]
                extra = packets["extra"]
                assert extra["base"] == 1
                assert all(
                    w["stock"] <= w["any"] and w["evidence"] <= w["base"] for w in packets.values()
                )
                if case["stage"] != "none":
                    assert all(w["evidence"] <= w["trial"] for w in packets.values())
                if int(cap) <= 8192:
                    prev = case["packets"][cap][method]
                    assert extra["bytes"] == prev["size"] and extra["stock"] == (
                        prev["stock"] == case["targets"]["stock"]
                    )
                    assert extra["trial"] == (
                        case["changes"] > 0 and prev["chosen"] == case["targets"]["chosen"]
                    )
                    assert extra["any"] == any(
                        method in a["all"]["matches"][cap] for a in bank[k]["patches"]
                    )
                q = tab[cap][method]
                assert 0 <= alone["bytes"] <= int(cap) and 0 <= extra["bytes"] <= int(cap)
                q.update(alone)
                q.update(
                    plan=block["plan"],
                    first=int(case["stage"] == "first" and alone["trial"]),
                    extension=int(case["stage"] == "extension" and alone["trial"]),
                    first_full=int(case["stage"] == "first" and alone["evidence"]),
                )
                for label in ("trial", "stock", "any", "evidence"):
                    q[label + "_with_opening"] += extra[label]
                    q[label + "_gained"] += int(alone[label] > extra[label])
                    q[label + "_lost"] += int(alone[label] < extra[label])
    for cap, modes in tab.items():
        for c in modes.values():
            assert c["first"] + c["extension"] == c["trial"]
            assert c["first"] <= 8 and c["extension"] <= 15
    assert tab["8192"]["branch"]["trial"] == 21 and tab["2048"]["primary"]["first"] == 8
    return tab


def crossover():
    dataset = get("crossover")
    cases, control = dataset["cases"], dataset["control"]
    assert len(cases) == len(control) == 29
    seen = set()
    counter = Counter()
    for a, b in zip(cases, control, strict=True):
        m = a["width"]
        key = (m, a["group"], a["long_active"])
        assert key not in seen and key == (b["width"], b["group"], b["long_active"])
        seen.add(key)
        q = a["by_mode"]
        for k, v in q.items():
            assert len(v) == (4 if k == "serial" else 3)
            assert all(i > 0 for i in v)
            counter[k] += sum(v)
            if k in ("available", "parallel"):
                assert b[k] == v
        assert a["equal_without_schema"] == [False] * 3 and b["same"] == [True] * 3
        assert (
            b["definition"]
            == a["overhead"]
            == [u - v for u, v in zip(q["available"], q["parallel"], strict=True)]
            == [553] * 3
        )
        assert a["unused"] >= 0
        assert a["predicted"] == 1791 - 336 * m - 2 * a["unused"]
        measured = sum(q["conditional"]) - sum(q["parallel"])
        assert a["difference"] == measured == a["predicted"]
        if a["group"] == "below":
            assert measured == 1
        if a["group"] == "above":
            assert measured == -1
        if a["group"] == "short":
            assert a["unused"] == 0
        counter.update(
            cases=1,
            conditional_cheaper=int(measured < 0),
            conditional_installed=int(measured < sum(a["overhead"])),
            below=int(measured == 1),
            above=int(measured == -1),
            definition_checks=len(b["same"]),
            vs_serial=int(sum(q["serial"]) > sum(q["conditional"])),
        )
    expected = {
        (m, g, sl)
        for m in range(2, 9)
        for g in (("above", "below") if m <= 5 else ("short",))
        for sl in (False, True)
    }
    expected |= {(m, "mixed", True) for m in range(2, 9)}
    assert seen == expected
    assert counter["conditional_cheaper"] == 19 and counter["conditional_installed"] == 29
    counter["until_loss"] = (counter["parallel"] - counter["conditional"]) // 553 + 1
    return dict(
        summary=counter, edges={str(m): max(0, 1 + (1791 - 336 * m) // 2) for m in range(2, 9)}
    )


def summary():
    if sys.version_info < (3, 11) or not __debug__:
        raise SystemExit("Use Python 3.11 or later with assertions.")
    return dict(
        repairs=public(),
        field=field(),
        client=wiring(),
        placement=controllers(),
        issued=issued(),
        large_edits=large_edits(),
        task_groups=task_groups(),
        opening=opening_without_history(),
        crossover=crossover(),
    )


if __name__ == "__main__":
    print(json.dumps(summary(), indent=1, sort_keys=True))
