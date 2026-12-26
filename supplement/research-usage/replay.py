"""Reproduce the fixed event projections. All joins and estimates are local."""

import json
import sys
from collections import Counter, defaultdict
from decimal import ROUND_HALF_EVEN, Decimal
from hashlib import sha256
from itertools import chain
from pathlib import Path

from meter import MODEL, Incomplete, Meter, Usage, standard

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "research-claude-sources"
MODES = ("requests", "parity", "fallback")
TARIFF = ("service_tier", "inference_geo", "speed")
USAGE = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)
FINAL = (
    "inputTokens",
    "cacheCreationInputTokens",
    "cacheReadInputTokens",
    "outputTokens",
)
SPLIT = ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens")


def verify(condition, reason):
    if not condition:
        raise ValueError(reason)


def subset(x, keys):
    return {k: x[k] for k in keys if k in x}


def safe_usage(data):
    source = data or {}
    out = subset(source, USAGE + TARIFF)
    out["server_tool_use"] = subset(
        source.get("server_tool_use") or {}, ("web_search_requests",)
    )
    out["cache_creation"] = subset(source.get("cache_creation") or {}, SPLIT)
    return out


def project(events):
    """Whitelist numeric telemetry before producing the two price-blind views."""
    for e in events:
        kind = e.get("type")
        out = subset(e, ("type", "session_id"))
        if kind == "system":
            if e.get("subtype") in ("task_progress", "task_notification") and e.get(
                "usage"
            ):
                yield {**out, "subtype": e["subtype"], "usage": {"present": True}}
        elif kind == "assistant":
            message = e.get("message") or {}
            yield {
                **out,
                "request_id": e.get("request_id"),
                "parent_tool_use_id": bool(e.get("parent_tool_use_id")),
                "message": {
                    **subset(message, ("id", "model")),
                    "usage": safe_usage(message.get("usage")),
                },
            }
        elif kind == "result":
            models = {
                k: subset(
                    v,
                    FINAL
                    + ("canonicalModel", "provider", "costBasis", "webSearchRequests"),
                )
                for k, v in (e.get("modelUsage") or {}).items()
            }
            yield {
                **out,
                "uuid": e.get("uuid"),
                "usage": safe_usage(e.get("usage")),
                "modelUsage": models,
                "subagent_stats": subset(e.get("subagent_stats") or {}, ("spawned",)),
            }


def hidden(event, mode):
    if event["type"] != "result" or mode == "parity":
        return event
    if mode == "fallback":
        return {k: v for k, v in event.items() if k != "modelUsage"}
    return {**event, "usage": subset(event["usage"], TARIFF + ("server_tool_use",))}


def predictions(stream):
    meters = {key: Meter(key) for key in MODES}
    answers = {}
    for event in stream:
        for label, meter in meters.items():
            if label in answers:
                continue
            try:
                meter.add(hidden(event, label))
            except Incomplete as e:
                answers[label] = str(e)
    for label, meter in meters.items():
        if label not in answers:
            try:
                answers[label] = {
                    k: session.inspect(label) for k, session in meter.sessions.items()
                }
                if not answers[label]:
                    answers[label] = "no_sessions"
            except Incomplete as e:
                answers[label] = str(e)
    return meters, answers


def reference(events):
    groups = defaultdict(list)
    for e in events:
        if e.get("type") == "result":
            groups[e.get("session_id")].append(e)
    totals = {}
    for sid, rows in groups.items():
        last = rows[-1]
        m = (last.get("modelUsage") or {}).get(MODEL, {})
        if (
            not sid
            or last.get("total_cost_usd") is None
            or any(type(m.get(k)) is not int or m[k] < 0 for k in FINAL)
        ):
            return {}

        def nano(x):
            return int((Decimal(x) * 10**9).to_integral_value(rounding=ROUND_HALF_EVEN))

        totals[sid] = (
            tuple(m[k] for k in FINAL),
            nano(last["total_cost_usd"]),
            nano(m["costUSD"]) if m.get("costUSD") is not None else None,
        )
    return totals


def quantities(target, answers):
    if isinstance(answers, str):
        return {"error": answers}
    if answers.keys() != target.keys():
        return {"error": "incomplete_session"}
    return {
        "reported": sum(standard(v[:4], v.long) for v in answers.values()),
        "counts": all(v[:4] == target[k][0] for k, v in answers.items()),
        "long": sum(v.long for v in answers.values()),
        "impossible": any(v.long > v.write for v in answers.values()),
    }


def controls(meters, estimates):
    """Alternative reconstructions see no dollars. Long-write controls share end counts."""
    output = {}
    a = meters["requests"].sessions
    b = meters["fallback"].sessions
    for label in (
        "all_short",
        "all_long",
        "all_occurrences",
        "parent_only",
        "last_ttl",
        "sum_ttl",
        "last_local",
        "no_child",
        "once_per_request",
    ):
        views = {}
        for sid, state in a.items():
            if not state.results or sid not in b or not b[sid].results:
                views = "incomplete_session"
                break
            counts = next(reversed(state.results.values()))[0]
            local = b[sid]
            latest = next(reversed(local.results.values()))[1]
            if label == "no_child" and local.child:
                views = "child_evidence"
                break
            if label in ("last_local", "no_child"):
                views[sid] = latest
            elif label == "once_per_request":
                views[sid] = Usage(
                    *(
                        sum(rec[2][j] for rec in state.requests.values())
                        for j in range(5)
                    )
                )
            else:
                long = {
                    "all_short": 0,
                    "all_long": counts[1],
                    "all_occurrences": state.occurrence_long,
                    "parent_only": sum(
                        v.long for _, child, v in state.requests.values() if not child
                    ),
                    "last_ttl": latest.long,
                    "sum_ttl": sum(r.long for _, r in local.results.values()),
                }[label]
                views[sid] = Usage(*counts, long)
        if (
            isinstance(estimates["requests"], str)
            and estimates["requests"] != "impossible_write_partition"
        ):
            views = estimates["requests"]
        if (
            label in ("last_local", "no_child", "last_ttl", "sum_ttl")
            and isinstance(estimates["fallback"], str)
            and estimates["fallback"]
            not in ("child_evidence", "multiple_results", "input_mismatch")
        ):
            views = estimates["fallback"]
        output[label] = views
    return output


def faults(events):
    yield "replay_stream", chain(events, events)
    yield (
        "duplicate_assistants",
        (e for e in events for _ in range(2 if e["type"] == "assistant" else 1)),
    )
    for i, e in enumerate(events):
        if (
            e["type"] == "assistant"
            and type(e["message"]["usage"].get("input_tokens")) is int
            and e.get("request_id")
        ):
            m = e["message"]
            bad = {
                **e,
                "message": {
                    **m,
                    "usage": {
                        **m["usage"],
                        "input_tokens": m["usage"]["input_tokens"] + 1,
                    },
                },
            }
            yield "conflict", chain(events[: i + 1], [bad], events[i + 1 :])
            break
    for e in events:
        if (
            e["type"] == "assistant"
            and e["message"]["usage"]["cache_creation"].get(
                "ephemeral_1h_input_tokens", 0
            )
            > 0
        ):
            missing = e.get("session_id"), e.get("request_id")
            yield (
                "missing",
                (
                    x
                    for x in events
                    if x["type"] != "assistant"
                    or (x.get("session_id"), x.get("request_id")) != missing
                ),
            )
            break


def single(raw_events):
    events = list(project(raw_events))
    meters, estimates = predictions(events)
    target = reference(raw_events)
    result = {"priced": bool(target)}
    if not target:
        return result
    dollars = sum(x[1] for x in target.values())
    independently = (
        sum(x[2] for x in target.values())
        if all(x[2] is not None for x in target.values())
        else None
    )
    controls_map = controls(meters, estimates)
    measures = {
        k: quantities(target, v) for k, v in {**estimates, **controls_map}.items()
    }
    assistants = [e for e in events if e["type"] == "assistant"]
    observed = {(e.get("session_id"), e["request_id"]): e for e in assistants}
    results = [e for e in events if e["type"] == "result"]

    def tag(e):
        return e["message"]["usage"] if e["type"] == "assistant" else e["usage"]

    geo = Counter(tag(e).get("inference_geo") for e in assistants + results)
    if set(geo) == {"not_available"}:
        # Exploratory only. Main predictions above were computed on unchanged events.
        comparison = []
        for e in events:
            if e["type"] == "assistant":
                m = e["message"]
                comparison.append(
                    {
                        **e,
                        "message": {
                            **m,
                            "usage": {**m["usage"], "inference_geo": "global"},
                        },
                    }
                )
            elif e["type"] == "result":
                comparison.append(
                    {**e, "usage": {**e["usage"], "inference_geo": "global"}}
                )
            else:
                comparison.append(e)
        _, hypotheses = predictions(comparison)
        result["diagnostic"] = quantities(target, hypotheses["requests"])
    if "reported" in measures["fallback"] and not measures["fallback"]["counts"]:
        result["mismatch"] = [
            sum(v[0][i] - estimates["fallback"][k][i] for k, v in target.items())
            for i in range(4)
        ]
    result.update(
        {
            "target": dollars,
            "per_model_difference": None
            if independently is None
            else independently - dollars,
            "write": sum(x[0][1] for x in target.values()),
            "sessions": len(target),
            "child": any(
                e.get("parent_tool_use_id")
                or e["type"] == "system"
                or (e.get("subagent_stats") or {}).get("spawned")
                for e in events
            ),
            "deliveries": len(assistants),
            "requests": len(observed),
            "parent_requests": sum(
                not e.get("parent_tool_use_id") for e in observed.values()
            ),
            "child_long": sum(
                e["message"]["usage"]["cache_creation"].get(
                    "ephemeral_1h_input_tokens", 0
                )
                for e in observed.values()
                if e.get("parent_tool_use_id")
            ),
            "results": len({(e.get("session_id"), e["uuid"]) for e in results}),
            "geography": next(iter(geo)) if len(geo) == 1 else "mixed",
            "estimators": measures,
            "stress": {},
        }
    )
    for variant, stream in faults(events):
        _, damaged = predictions(stream)
        result["stress"][variant] = {}
        for mode in MODES:
            before = measures[mode]
            after = quantities(target, damaged[mode])
            if "error" in after:
                code = "abstained" if "error" not in before else "still_abstained"
            elif "error" in before:
                code = "new_report"
            elif before == after:
                code = "unchanged"
            else:
                code = "changed"
            result["stress"][variant][mode] = (
                code,
                after.get("error"),
                after.get("reported") == dollars if "reported" in after else None,
            )
    return result


def source_modules():
    for row in (HERE / "frozen.sha256").read_text().splitlines():
        h, name = row.split("  ", 1)
        verify(
            sha256((HERE / name).read_bytes()).hexdigest() == h,
            "changed study dependency",
        )
    sys.path.insert(0, str(STUDY))
    import opus
    import records
    import source

    return source, records, opus


def panel(root, effort, task, dev=False, online=False):
    source, records, opus = source_modules()
    pin = opus.OPUS_PINS[effort]
    cases, files = opus.index(root, effort, online)
    observations = []
    screening = Counter()
    for case in cases:
        if source.development(case) != dev:
            continue
        name = source.trace_name(task, case)
        f = files[name]
        if online:
            source.materialize(
                root / effort, pin["dataset"], pin["revision"], name, f, True
            )
        doc = json.loads(source.read_file(root / effort, name, f), parse_float=Decimal)
        screening["assigned"] += 1
        if not records.provenance(doc, MODEL, effort, screening):
            continue
        obs = single(doc["claude_json_events"])
        obs["owner"] = source.owner(case)
        obs["tie"] = sha256(case.encode()).hexdigest()
        observations.append(obs)
    verify(screening["assigned"] == (55 if dev else 110), "assignment discrepancy")
    return observations, {
        k: screening[k]
        for k in (
            "assigned",
            "strict",
            "strict_uncertain",
            "header_match",
            "launch_match",
            "other_model",
            "claude_code_2_1_280",
        )
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--dev", action="store_true")
    args = parser.parse_args()
    values, counts = panel(args.root, "high", "codegen", args.dev)
    print(counts)
    for mode in MODES:
        print(
            mode,
            Counter(
                x["estimators"][mode].get("error")
                or (
                    "exact"
                    if x["estimators"][mode]["reported"] == x["target"]
                    else "miss"
                )
                for x in values
                if x["priced"]
            ),
        )
