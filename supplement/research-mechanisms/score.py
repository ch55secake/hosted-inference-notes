"""Pure, offline analysis of the numeric replays; no benchmark code is executed."""
import collections
from fractions import Fraction
import json
import math
import random
import statistics as st

SONNET = "claude-sonnet-4"
APPS = "gpt-4-0314"
PROFILES = {
    # fresh, generated, 30-minute write, hit, prefix state, extra reasoning,
    # output cap (0 = no change), local-work multiplier
    "short": (8, 40, 10, .40, "none", 256, 0, 1),
    "cold4k": (8, 40, 10, .40, "write", 256, 0, 1),
    "warm4k": (8, 40, 10, .40, "hit", 256, 0, 1),
    "text_only": (8, 40, 10, .40, "none", 0, 0, 1),
    "cheap_patch": (.10, .50, .125, .01, "hit", 0, 32, 10),
}
ARMS = ("one", "retry", "tier0", "first", "singleton", "agree",
        "rescue-first", "rescue-near", "tail-first", "tail-near", "tail-pivot",
        "project-near", "project-pivot")


def win(x):
    return x.get("green", True) and x["blind"] and x["pack"]


def examples(rows, model):
    for r in rows:
        for g in r["groups"]:
            a = g["answers"]
            if model == APPS:
                yield r, g, a["a"], a["b"], a.get("c")
            else:
                # Average uniformly over three starts, not over 492 independent problems.
                for j in range(3):
                    yield (r, g, *(a[f"{model}.run_{(j+k)%3}"] for k in range(3)))


def plan(obs, arm):
    """Select only by public evidence. Local entries contain no visible failures."""
    r, g, a, b, c = obs
    s, local = g["stats"], g["local"]
    apps = "ref" not in r
    calls, ms, selected, feedback = [], 0, None, False

    def search_ms(mode):
        precheck = 0 if apps else g["source"]["ms"]
        if not s["attempted"]:
            return precheck
        if mode == "tier0":
            return precheck + (s["first_ms"] if s["simple_n"] else s["simple_ms"] or s["search_ms"])
        if mode == "first":
            return precheck + (s["first_ms"] or s["search_ms"])
        if mode == "singleton":
            return precheck + s["search_ms"]
        return precheck + s["total_ms"]

    # On APPS the draft itself costs one API call. On HE the draft is the bug.
    if apps:
        calls.append(a)
    if arm in ("tier0", "first", "singleton", "agree"):
        ms += search_ms(arm)
        if local and {"tier0": s["simple_n"] > 0, "first": True,
                      "singleton": len(local) == 1, "agree": s["classes"] == 1}[arm]:
            selected = local[0]
    if selected is None:
        if not apps:
            calls.append(a)
        if not a["green"] and arm not in ("one", "rescue-first", "rescue-near"):
            feedback = arm == "feedback" and c is not None
            calls.append(c if feedback else b)
            if arm == "three" and not b["green"]:
                calls.append(c)
        last = calls[-1]
        if arm.startswith("project-") or (arm.startswith(("tail-", "rescue-")) and not last["green"]):
            mode = arm.split("-")[-1]
            ms += search_ms(mode)
            if local:
                if mode == "first":
                    selected = local[0]
                else:
                    ms += last["pivot_ms" if mode == "pivot" else "project_ms"]
                    selected = local[last["pivot" if mode == "pivot" else "nearest"]]

    # Charge measured process setup once per independent episode. All API
    # verification, including failed attempts, is charged. Offline labels are not.
    boot = max(0, r["wall_ms"] - r["selection_ms"] - r["replay_ms"])
    seconds = (ms + sum(x["ms"] for x in calls) + boot) / 1000
    return dict(result=selected if selected is not None else calls[-1], local=selected is not None,
                outputs=[x["out"] for x in calls], seconds=seconds,
                fresh=(r["prompt"] + 96) * len(calls) + (a["out"] + 128 if feedback else 0))


def bill(plan, scenario):
    """Expected expense and serial time scenario, not original invoices or model latency."""
    inp, out, write, hit, state, reasoning, cap, mult = PROFILES[scenario]
    n = len(plan["outputs"])
    generated = sum(min(cap, x) if cap else x for x in plan["outputs"]) + reasoning * n
    cache = 0
    if n and state != "none":
        cache = 4096 * ((write if state == "write" else hit) + (n - 1) * hit)
    # Independent 2% transient failures, conservative full re-charge to success.
    api = (inp * plan["fresh"] + generated * out + cache) / 1e6 / .98
    coordination = n * .08 / .98
    local = plan["seconds"] * mult + .25 + coordination
    return api + .10 * local / 3600, local + (n * .65 + generated / 70) / .98, api


def interval(sample, arm, control):
    clusters = collections.defaultdict(list)
    for (r, *_), a, b in zip(sample, arm, control):
        clusters[r["id"]].append(int(win(a["result"])) - int(win(b["result"])))
    deltas = [sum(t) for t in clusters.values()]
    assert len({len(t) for t in clusters.values()}) == 1
    rng = random.Random(725)
    draws = sorted(sum(rng.choices(deltas, k=len(deltas))) for _ in range(5000))
    return [round(100 * draws[i] / len(sample), 3) for i in (125, 4874)]


def describe(sample, plans, ref, ci):
    wins = sum(win(a["result"]) for a in plans)
    added = sum(win(a["result"]) and not win(b["result"]) for a, b in zip(plans, ref))
    lost = sum(win(b["result"]) and not win(a["result"]) for a, b in zip(plans, ref))
    green = sum(a["result"].get("green", True) for a in plans)
    m = dict(n=len(sample), joint=wins, blind=sum(a["result"]["blind"] for a in plans),
             green=green, green_but_wrong=green - wins,
             calls=sum(len(a["outputs"]) for a in plans),
             out_tokens=sum(sum(a["outputs"]) for a in plans),
             in_tokens=sum(a["fresh"] for a in plans),
             measured_local_s=round(sum(a["seconds"] for a in plans), 4),
             added=added, displaced=lost, local=sum(a["local"] for a in plans),
             local_good=sum(a["local"] and win(a["result"]) for a in plans),
             joint_delta_pp=round(100 * (added - lost) / len(sample), 3))
    if ci:
        m["paired_95_pp"] = interval(sample, plans, ref)
    m["scenarios"] = {}
    for profile in PROFILES:
        costs, times, fees = zip(*(bill(a, profile) for a in plans))
        relative = (sum(costs) / wins) / (sum(bill(b, profile)[0] for b in ref) /
                                         sum(win(b["result"]) for b in ref))
        m["scenarios"][profile] = dict(api_usd=round(sum(fees), 6), total_usd=round(sum(costs), 6),
                                      usd_per_win=round(sum(costs) / wins, 7),
                                      savings_pct=round(100 * (1 - relative), 3),
                                      p50_s=round(st.median(times), 4),
                                      p95_s=round(st.quantiles(times, n=100)[94], 4),
                                      seconds_per_win=round(sum(times) / wins, 4))
    return m


def retry_oracle(live, calls, solved):
    """Exact APPS minimum with hidden grades, counting each chosen retry."""
    # Fix every first call and every outcome outside the nonempty lists.
    # On each list the oracle either uses the best local edit for free
    # or spends one call and receives the recorded retry verdict.
    reachable = {(calls - len(live), solved - sum(win(x) for _, x in live))}
    for group, retry in live:
        choices = [(0, any(map(win, group["local"]))), (1, win(retry))]
        reachable = {(c + cost, j + passed) for c, j in reachable for cost, passed in choices}
    ratio, c, j = min((Fraction(c, j), c, j) for c, j in reachable if j > 0)
    saving = 1 - ratio / Fraction(calls, solved)
    return dict(calls=c, solves=j, skipped=calls - c, savings_pct=round(100 * float(saving), 6))


def opportunities(sample, ref):
    """Grade ceilings only here, after the implementable policies have run."""
    live = [(g, x["result"]) for (_, g, *_), x in zip(sample, ref) if g["local"]]
    better = sum(not win(x) and any(map(win, g["local"])) for g, x in live)
    worse = sum(win(x) and not any(map(win, g["local"])) for g, x in live)
    # Relaxation in the mechanism's favor: skip all eligible API work for
    # free, keep EVERY fallback win (even displaced ones), take all new wins.
    calls = sum(len(x["outputs"]) for x in ref)
    solved = sum(win(x["result"]) for x in ref)
    apps = "ref" not in sample[0][0]
    saved = sum(len(x["outputs"]) - int(apps) for (_, g, *_), x in zip(sample, ref) if g["local"])
    ret = dict(eligible=len(live), control_on_list=sum(win(x) for _, x in live),
               first_on_list=sum(win(g["local"][0]) for g, _ in live),
               pivot_perfect=sum(any(win(g["local"][j]) for j in g["stats"]["representatives"])
                                 for g, _ in live),
               list_perfect=sum(any(map(win, g["local"])) for g, _ in live),
               adds=better, loses=worse, removable_calls=saved,
               calls_to_skip_for_20pct=math.ceil(calls - .8 * calls * (solved + better) / solved),
               free_calls_per_win_bound_pct=round(100 * (1 - (1-saved/calls) * solved/(solved+better)), 3))
    ret["free_all_in_bound_pct"] = {}
    for profile in PROFILES:
        total = sum(bill(x, profile)[0] for x in ref)
        unavoidable = 0
        for obs, x in zip(sample, ref):
            if obs[1]["local"]:
                if apps:
                    unavoidable += bill(plan(obs, "one"), profile)[2]  # first inference only
            else:
                unavoidable += bill(x, profile)[0]
        ret["free_all_in_bound_pct"][profile] = round(
            100 * (1 - unavoidable / total * solved / (solved + better)), 3)
    if apps:
        assert all(len(x["outputs"]) == 2 for (_, g, *_), x in zip(sample, ref) if g["local"])
        ret["retry_oracle"] = retry_oracle(live, calls, solved)
        retries = calls - len(sample)
        retry_wins = solved - sum(win(obs[2]) for obs in sample)
        ret["prepaid_first_call"] = dict(retries=retries, retry_wins=retry_wins,
            retry_oracle=retry_oracle(live, retries, retry_wins),
            free_calls_per_win_bound_pct=round(
                100 * (1 - (1-saved/retries) * retry_wins/(retry_wins+better)), 3))
    return ret


def channel(sample, ref, apps):
    # On HE a is the generated repair. On APPS a is the faulty draft itself;
    # use the fresh second answer as the only possible behavioral message.
    subset = [(r["id"], g, p["result"] if apps else a)
              for (r, g, a, *_), p in zip(sample, ref)
              if g["local"] and (p["result"] if apps else a)["valid"]
              and not (p["result"] if apps else a)["green"]]
    def success(g, x, key):
        return win(g["local"][0 if key == "first" else x[key]])
    good, bad = set(), set()
    for i, g, x in subset:
        a, b = success(g, x, "first"), success(g, x, "nearest")
        if a != b:
            (good if b else bad).add(i)
    return dict(n=len(subset), cases=len({i for i, _, _ in subset}),
                improved_tasks=sorted(good), harmed_tasks=sorted(bad),
                **{key: sum(success(g, x, key) for _, g, x in subset)
                   for key in ("first", "nearest", "pivot")},
                oracle=sum(any(map(win, g["local"])) for _, g, x in subset))


def run_model(rows, model, wide):
    sample = list(examples(rows, model))
    ref = [plan(obs, "retry") for obs in sample]
    modes = ARMS + (("feedback",) if model == APPS else ("three",))
    if model == APPS:
        modes = tuple(k for k in modes if k != "rescue-near")
    if wide:
        modes = ("one", "retry", "first", "singleton", "agree", "tail-first", "tail-near")
    policies = {name: [plan(obs, name) for obs in sample] for name in modes}
    metrics = {name: describe(sample, plans, ref,
                              model in (SONNET, APPS) and name in ("first", "agree", "singleton", "tail-near"))
               for name, plans in policies.items()}
    # Executable-only and reference-concordant sensitivity. Conditional, not
    # a prospective filter. Do not use as the main metric.
    def subset(predicate):
        indices = [i for i, (r, _, a, *rest) in enumerate(sample) if predicate(r, a)]
        return dict(n=len(indices), **{k: sum(win(p[i]["result"]) for i in indices) for k, p in policies.items()})
    checks = dict(valid=subset(lambda r, a: a["valid"]),
                  calibrated=subset(lambda r, a: "ref" not in r or
                                    (r["ref_visible"] and win(r["ref"]))),
                  direct_archive=sum(a["original"] for _, _, a, *_ in sample),
                  direct_archive_disagreement=sum((a["pack"] if model != APPS else win(a)) != a["original"]
                                                  for _, _, a, *_ in sample))
    if model == APPS:
        checks["feedback_available"] = sum(c is not None and not a["green"] for _, _, a, _, c in sample)
        # Sensitivity only: omit any pair in which either full hidden replay
        # timed out, and separately any pair disagreeing with a source verdict.
        for field, omit in (("timeout", lambda a: a["timed_out"]),
                            ("archive_mismatch", lambda a: win(a) != a["original"])):
            sub = [obs for obs in sample if not any(map(omit, obs[2:4]))]
            checks["excluding_" + field] = dict(n=len(sub), **opportunities(sub, [plan(o, "retry") for o in sub]))
    return dict(policies=metrics, ceiling=opportunities(sample, ref), checks=checks,
                failed_executable_channel=channel(sample, ref, model == APPS))


def diagnostics(rows):
    groups = [g for r in rows for g in r["groups"]]
    tried = [g["stats"] for g in groups if g["stats"]["attempted"]]
    def describe_list(gs):
        live = [g for g in gs if g["local"]]
        return dict(n=len(live), first=sum(win(g["local"][0]) for g in live),
                    any=sum(any(map(win, g["local"])) for g in live),
                    mixed=sum(any(map(win, g["local"])) and not all(map(win, g["local"])) for g in live),
                    first_timeout=sum(g["local"][0]["timed_out"] for g in live),
                    timeout_or_any=sum(any(win(x) or x["timed_out"] for x in g["local"]) for g in live))
    return dict(tasks=len(rows), inputs=sum(r["blind_n"] for r in rows), attempts=len(groups),
                triggered=len(tried), capped=sum(s["cutoff"] for s in tried),
                edits=sum(s["tried"] for s in tried), survivors=sum(s["n"] for s in tried),
                probes=sum(s["probes"] for s in tried), separating=sum(s["splits"] for s in tried),
                affected_tasks=sum(any(g["local"] for g in r["groups"]) for r in rows),
                all=describe_list(groups), singleton=describe_list(g for g in groups if len(g["local"]) == 1),
                agreement=describe_list(g for g in groups if g["stats"]["classes"] == 1),
                disagreement=describe_list(g for g in groups if g["stats"]["classes"] > 1),
                search_s=round(sum(s["total_ms"] for s in tried)/1000, 3),
                probe_s=round(sum(s["total_ms"]-s["search_ms"] for s in tried)/1000, 3),
                search_median_ms=round(st.median(s["total_ms"] for s in tried), 2),
                search_p95_ms=round(st.quantiles([s["total_ms"] for s in tried], n=100)[94], 2),
                replay_s=round(sum(r["replay_ms"] for r in rows)/1000, 3),
                timeouts=dict(sum((collections.Counter(r["counts"]) for r in rows), collections.Counter())),
                failed_reference=[r["id"] for r in rows if "ref" in r and not (win(r["ref"]) and r["ref_visible"])])


def score(filename):
    wide = "wide" in filename
    apps = filename.startswith("apps")
    with open(filename + ".jsonl") as f:
        rows = list(map(json.loads, f))
    assert len(rows) == len({r["id"] for r in rows}) == (175 if apps else 164)
    for r in rows:
        assert r["blind_n"] > 0
        for g in r["groups"]:
            s = g["stats"]
            assert s["n"] == len(g["local"]) == len(s["labels"])
            assert 0 <= s["classes"] <= s["n"] and (s["classes"] > 1) == bool(s["splits"])
            assert (not s["cutoff"] if wide else s["tried"] <= 192)
            assert not g["local"] or not g["source"]["green"]
    models = [APPS] if apps else sorted({k.split(".run_")[0] for k in rows[0]["groups"][0]["answers"]})
    if wide and not apps:
        models = [SONNET]
    result = {m: run_model(rows, m, wide) for m in models}
    result["diagnostics"] = diagnostics(rows)
    if not apps and not wide:
        pooled = list(obs for model in models for obs in examples(rows, model))
        result["diagnostics"]["failed_executable_channel"] = channel(
            pooled, [plan(o, "retry") for o in pooled], False)
    return result


if __name__ == "__main__":
    results = {}
    for suite in ("he", "apps", "he-wide", "apps-wide"):
        data = results[suite] = score(suite)
        print(suite, data["diagnostics"]["all"])
        for name, result in data.items():
            if name != "diagnostics":
                p = result["policies"]
                print(name, "joint / API calls:", *(f"{k}={p[k]['joint']}/{p[k]['calls']}"
                                                     for k in ("one", "retry", "first", "agree", "tail-near")))
    with open("results.json", "w") as f:
        json.dump(results, f, indent=2)
        f.write("\n")
