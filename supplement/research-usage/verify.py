"""Independent primary audit using message IDs, cents per million and price residuals."""

import argparse
import json
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from math import isclose
from pathlib import Path
from random import Random

from replay import HERE, source_modules, verify


def check_release():
    checks = (HERE / "SHA256SUMS").read_text().splitlines()
    seen = set()
    for line in checks:
        expected, name = line.split("  ", 1)
        verify(name == Path(name).name and name not in seen, "unsafe release path")
        seen.add(name)
        verify(
            sha256((HERE / name).read_bytes()).hexdigest() == expected,
            "changed " + name,
        )
    verify(
        {
            "protocol.md",
            "summary.json",
            "meter.py",
            "replay.py",
            "report.py",
            "verify.py",
        }
        <= seen,
        "missing release files",
    )


def audit_one(events):
    messages = {}
    request_ids = {}
    observed = 0
    latest = {}
    local = {}
    nested = False
    for e in events:
        if e["type"] == "assistant":
            msg = e["message"]
            session = e["session_id"]
            value = msg["usage"]
            lifetime = value["cache_creation"]["ephemeral_1h_input_tokens"]
            verify(
                lifetime + value["cache_creation"]["ephemeral_5m_input_tokens"]
                == value["cache_creation_input_tokens"],
                "cache partition",
            )
            seen_id = (session, msg["id"])
            req = (session, e["request_id"])
            typed = (
                value["input_tokens"],
                value["cache_creation_input_tokens"],
                value["cache_read_input_tokens"],
                lifetime,
            )
            verify(
                messages.setdefault(seen_id, typed) == typed
                and request_ids.setdefault(req, seen_id) == seen_id,
                "id inconsistency",
            )
            observed += lifetime
            nested |= bool(e.get("parent_tool_use_id"))
        if e["type"] == "result":
            latest[e["session_id"]] = e
            local[(e["session_id"], e["uuid"])] = e["usage"]["cache_creation"][
                "ephemeral_1h_input_tokens"
            ]
            nested |= bool(e["subagent_stats"]["spawned"])
        if e["type"] == "system" and e.get("subtype") in (
            "task_progress",
            "task_notification",
        ):
            nested |= bool(e.get("usage"))
    verify(
        len(messages) == len(request_ids) and len(latest) == 1,
        "primary session or mapping changed",
    )
    result = next(iter(latest.values()))
    model = result["modelUsage"]["claude-opus-5-5"]
    target = round(Decimal(result["total_cost_usd"]) * 1_000_000_000)
    # Work in cents per million, then multiply by ten to obtain nanodollars.
    fresh = model["inputTokens"]
    write = model["cacheCreationInputTokens"]
    cached = model["cacheReadInputTokens"]
    output = model["outputTokens"]
    base = 10 * (400 * fresh + 500 * write + 20 * cached + 2000 * output)
    implied, remainder = divmod(target - base, 3000)
    captures = tuple(sum(column) for column in zip(*messages.values(), strict=True))
    verify(
        remainder == 0 and implied == captures[-1],
        "implied lifetime differs from message-level tally",
    )
    verify(0 <= implied <= write, "impossible target")
    u = result["usage"]
    local_counts = (
        u["input_tokens"],
        u["cache_creation_input_tokens"],
        u["cache_read_input_tokens"],
        u["output_tokens"],
    )
    qualifies = (
        not nested
        and len(local) == 1
        and captures[:3] == local_counts[:3]
        and captures[-1] == sum(local.values())
    )
    guard = qualifies and local_counts == (fresh, write, cached, output)
    return {
        "target": target,
        "all_short": base,
        "all_long": base + 3000 * write,
        "all_occurrences": base + 3000 * observed,
        "requests": base + 3000 * captures[-1],
        "last_ttl": base + 3000 * next(reversed(local.values())),
        "sum_ttl": base + 3000 * sum(local.values()),
        "local_accepted": int(qualifies),
        "local_exact": int(guard),
        "messages": len(messages),
    }


def direct(root, summary):
    source, records, opus = source_modules()
    keys, files = opus.index(root, "high")
    owner_groups = defaultdict(list)
    for case in keys:
        if source.development(case):
            continue
        path = source.trace_name("codegen", case)
        doc = json.loads(
            source.read_file(root / "high", path, files[path]), parse_float=Decimal
        )
        if records.provenance(doc, "claude-opus-5-5", "high", Counter()):
            owner_groups[source.owner(case)].append(
                audit_one(doc["claude_json_events"])
            )
    rows = [r for cohort in owner_groups.values() for r in cohort]
    primary = summary["codegen-high"]
    verify(len(rows) == primary["all"]["n"], "eligibility")
    verify(
        sum(r["messages"] for r in rows) == primary["telemetry_totals"]["requests"],
        "distinct events",
    )
    for label, sample in (
        ("all", rows),
        (
            "top_tenth",
            sorted(rows, key=lambda r: -r["target"])[: (len(rows) + 9) // 10],
        ),
    ):
        values = primary[label]
        verify(
            sum(r["target"] for r in sample) == values["reference_nusd"],
            "reference total",
        )
        for method in (
            "all_short",
            "all_long",
            "all_occurrences",
            "requests",
            "last_ttl",
            "sum_ttl",
        ):
            table = values["methods"][method]
            errors = [abs(r[method] - r["target"]) for r in sample]
            verify(
                sum(errors) == table["absolute_error_nusd"]
                and max(errors) == table["max_absolute_nusd"]
                and errors.count(0) == table["exact_price"],
                "alternative price equation",
            )
        guard = values["methods"]["fallback"]
        verify(
            sum(r["local_accepted"] for r in sample) == guard["reported"]
            and sum(r["local_exact"] for r in sample) == guard["exact_both"],
            "guard decisions",
        )
    cohort = []
    for owner in sorted(owner_groups):
        rr = owner_groups[owner]
        cohort.append(
            (
                sum(r["target"] for r in rr),
                sum(r["target"] - r["all_short"] for r in rr),
                len(rr),
                sum(r["local_accepted"] for r in rr),
            )
        )
    rng = Random(261236)
    error = []
    coverage = []
    for _ in range(10_000):
        spend, missed, count, accepted = 0, 0, 0, 0
        for i in rng.choices(range(len(cohort)), k=len(cohort)):
            a, b, c, d = cohort[i]
            spend += a
            missed += b
            count += c
            accepted += d
        error.append(Fraction(missed, spend))
        coverage.append(Fraction(accepted, count))
    for method, metric, values in (
        ("all_short", "weighted_absolute_error", error),
        ("fallback", "coverage", coverage),
    ):
        expected = primary["bootstrap"]["methods"][method][metric]["ci95"]
        values.sort()
        verify(
            all(
                isclose(float(values[pos]), expected[i], abs_tol=1e-13, rel_tol=0)
                for i, pos in enumerate((249, 9749))
            ),
            "paired bootstrap",
        )


def aggregate(summary):
    for section in summary.values():
        full = section["all"]
        verify(
            full["n"] + section["missing_reference"] == section["screen"]["strict"],
            "record inventory",
        )
        verify(
            section["child"]["reference_nusd"] + section["no_child"]["reference_nusd"]
            == full["reference_nusd"],
            "child amounts",
        )
        for label, method in full["methods"].items():
            verify(
                method["reported"] + sum(method["abstention_reasons"].values())
                == full["n"],
                "dispositions",
            )
            verify(
                method["exact_both"] <= method["exact_price"] <= method["reported"],
                "coverage order",
            )
            verify(
                method["reported"]
                == sum(
                    section[k]["methods"][label]["reported"]
                    for k in ("no_child", "child")
                ),
                "child coverage",
            )
            verify(
                (method["absolute_error_nusd"] or 0)
                == sum(
                    section[k]["methods"][label]["absolute_error_nusd"] or 0
                    for k in ("no_child", "child")
                ),
                "child errors",
            )
        for fault in section["faults"].values():
            for rec in fault.values():
                verify(
                    sum(rec["dispositions"].values()) == rec["applicable"],
                    "stress dispositions",
                )
                verify(
                    sum(rec["abstentions"].values())
                    + rec["exact_prices"]
                    + rec["incorrect_prices"]
                    == rec["applicable"],
                    "stress coverage",
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path)
    args = parser.parse_args()
    check_release()
    summary = json.loads((HERE / "summary.json").read_bytes())
    aggregate(summary)
    print("release and inventories verified")
    if args.raw:
        direct(args.raw, summary)
        print(
            "primary message-level residual, controls, tail and owner intervals verified"
        )


if __name__ == "__main__":
    main()
