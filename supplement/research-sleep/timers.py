"""Passively project study 35 timer evidence. All trial records stay in memory."""

import json
import re
import sys
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from itertools import pairwise
from math import isfinite
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research-frontier"))
from identity import SOURCE, SYSTEMS, category, lines, read_ids, tags

SECOND = 10**6
MINUTE = 60 * SECOND
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
TIMER = re.compile(
    r"^\s*sleep[ \t]+([0-9]{1,7})(?:\.([0-9]{1,6}))?([smh]?)[ \t]*"
    r"(;|\n|&&|&|\Z)"
)
CLOCK = re.compile(r"(?:^|[;\n])\s*(?:/bin/)?date(?:[ \t]+-u)?\s*\Z")
STAMP = re.compile(
    r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[ \t]+([A-Z][a-z]{2})[ \t]+([0-9]{1,2})"
    r"[ \t]+([0-9]{2}):([0-9]{2}):([0-9]{2})[ \t]+(?:UTC|GMT)[ \t]+([0-9]{4})"
)
MONTHS = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DISPOSITIONS = (
    "background",
    "interrupted",
    "timed_out",
    "error",
    "timeout_short",
    "conditional",
    "multiple",
    "unclear",
    "side_agent",
    "clock_invalid",
    "no_adjacent",
    "short",
    "compatible",
)


@dataclass
class Trial:
    task: int
    rank: int
    grade: int
    duration: int
    counts: Counter = field(default_factory=Counter)

    def mark(self, key, us):
        self.counts[key] += 1
        self.counts[key + "_us"] += us


def discard(data):
    """Never expose messages, reasoning or result prose to the analysis."""
    for k in (
        "reasoning_content",
        "thinking",
        "message",
        "description",
        "raw_tool_result",
        "content",
    ):
        data.pop(k, None)
    return data


def timestamp(instant):
    delta = instant - EPOCH
    return (delta.days * 86400 + delta.seconds) * SECOND + delta.microseconds


def utc(value):
    try:
        instant = datetime.fromisoformat(value)
        return timestamp(instant) if instant.tzinfo else None
    except (TypeError, ValueError, OverflowError):
        return None


def date_second(stdout):
    """Final nonblank line only. No platform time zone or locale dependence."""
    parts = stdout.rstrip().splitlines()
    match = STAMP.fullmatch(parts[-1].strip()) if parts else None
    if not match:
        return None
    day, mon, n, h, m, s, year = match.groups()
    try:
        instant = datetime(
            int(year), MONTHS.index(mon) + 1, int(n), int(h), int(m), int(s), tzinfo=UTC
        )
    except ValueError:
        return None
    return timestamp(instant) if DAYS[instant.weekday()] == day else None


def leading(command):
    match = TIMER.match(command) if isinstance(command, str) else None
    if not match:
        return None
    integral, fractional, suffix, sep = match.groups()
    us = int(integral) * SECOND + int((fractional or "").ljust(6, "0"))
    us *= {"": 1, "s": 1, "m": 60, "h": 3600}[suffix]
    if us == 0:
        return None
    return us, sep, bool(CLOCK.search(command[match.end() :]))


def mapping(x):
    return x if isinstance(x, dict) else {}


def results(step):
    return mapping(step.get("observation")).get("results") or []


def calls(step):
    return step.get("tool_calls") or []


def linked(mapping_object):
    return bool(
        mapping_object.get("subagent_trajectory_ref")
        or mapping_object.get("subagent_trajectories")
    )


def has_side_agent(step):
    extra = mapping(step.get("extra"))
    return bool(
        extra.get("is_sidechain")
        or extra.get("agent_id") is not None
        or step.get("is_sidechain")
        or step.get("agent_id") is not None
        or linked(extra)
        or linked(mapping(step.get("observation")))
        or linked(step)
        or any(
            linked(item) or linked(mapping(item.get("extra"))) for item in results(step)
        )
        or any(
            item.get("function_name") in ("Agent", "Task", "delegate", "spawn_agent")
            for item in calls(step)
        )
    )


def evidence(record):
    extra = mapping(record.get("extra"))
    metadata = mapping(extra.get("tool_result_metadata"))
    info = mapping(metadata.get("tool_use_result"))
    return extra, metadata, info


def flags(args, attached, sep):
    fields = [evidence(r) for r in attached]
    bg = (
        sep == "&"
        or bool(args.get("run_in_background"))
        or any(
            info.get(k) is not None
            for _, _, info in fields
            for k in ("backgroundTaskId", "backgroundOutputPath")
        )
    )
    interrupted = any(info.get("interrupted") is True for _, _, info in fields)
    timed = any(info.get("timedOutAfterMs") is not None for _, _, info in fields)
    err = any(
        extra.get("tool_result_is_error") is True or md.get("is_error") is True
        for extra, md, _ in fields
    )
    return {
        "background": bg,
        "interrupted": interrupted,
        "timed_out": timed,
        "error": err,
    }


def classify(step, call, args, attached, us, sep, markers, ids, side, bad_time, window):
    for key, active in markers.items():
        if active:
            return key
    limit = args.get("timeout")
    valid = type(limit) in (float, int) and isfinite(limit) and limit > 0
    if valid and limit * 1000 < us:
        return "timeout_short"
    if sep == "&&":
        return "conditional"
    if len(calls(step)) != 1:
        return "multiple"
    cid = call.get("tool_call_id")
    if not (
        cid
        and ids[cid] == 1
        and len(attached) == len(results(step)) == 1
        and ("timeout" not in args or valid)
    ):
        return "unclear"
    extra, _, info = evidence(attached[0])
    if not (
        extra.get("tool_result_is_error") is False
        and info.get("interrupted") is False
        and isinstance(info.get("stdout"), str)
        and isinstance(info.get("stderr"), str)
    ):
        return "unclear"
    if side:
        return "side_agent"
    if bad_time:
        return "clock_invalid"
    if not window:
        return "no_adjacent"
    return "compatible" if window[1] - window[0] >= us else "short"


def alignment(cnt, samples):
    """Expected alignments over all within-trial permutations, without simulation."""
    if not samples:
        return
    durations = sorted(d for d, _ in samples)
    gaps = sorted(g for _, g in samples)
    actual = sum(d <= g <= d + MINUTE for d, g in samples)
    observed_us = sum(d for d, g in samples if d <= g <= d + MINUTE)
    matches = [bisect_right(gaps, d + MINUTE) - bisect_left(gaps, d) for d in durations]
    placebo = sum(matches) / len(gaps)
    placebo_us = sum(d * n for d, n in zip(durations, matches, strict=True)) / len(gaps)
    for prefix in ("", "varied_") if durations[0] < durations[-1] else ("",):
        for k, v in {
            "eligible": len(durations),
            "eligible_us": sum(durations),
            "within60": actual,
            "within60_us": observed_us,
            "shuffle": placebo,
            "shuffle_us": placebo_us,
        }.items():
            cnt[prefix + k] += v


def project(steps, trial, start, end):
    assert end - start == trial.duration and end > start
    times = [utc(step.get("timestamp")) for step in steps]
    bad_time = None in times or any(x > y for x, y in pairwise(times))
    side = any(map(has_side_agent, steps))
    ids = Counter(c.get("tool_call_id") for st in steps for c in calls(st))
    cnt = trial.counts
    cnt["side_sessions"] += int(side)
    cnt["invalid_sessions"] += int(bad_time)
    last_end = start
    samples = []
    has_bg = False
    for i, step in enumerate(steps):
        if step.get("source") != "agent":
            continue
        window = None
        if (
            not bad_time
            and i + 1 < len(steps)
            and steps[i + 1].get("source") == "agent"
            and start <= times[i] < times[i + 1] <= end
        ):
            window = times[i], times[i + 1]
        for call in calls(step):
            cnt["tool_calls"] += 1
            if call.get("function_name") != "Bash":
                continue
            cnt["bash_calls"] += 1
            args = mapping(call.get("arguments"))
            match = leading(args.get("command"))
            attached = [
                item
                for item in results(step)
                if item.get("source_call_id") == call.get("tool_call_id")
            ]
            markers = flags(args, attached, match[1] if match else "")
            has_bg |= markers["background"]
            if not match:
                continue
            us, sep, clock = match
            trial.mark("detected", us)
            for key, active in markers.items():
                if active:
                    trial.mark("flag_" + key, us)
            disposition = classify(
                step,
                call,
                args,
                attached,
                us,
                sep,
                markers,
                ids,
                side,
                bad_time,
                window,
            )
            trial.mark(disposition, us)
            if disposition not in ("compatible", "short"):
                continue
            assert window
            t0, t1 = window
            assert last_end <= t0
            last_end = t1
            samples.append((us, t1 - t0))
            info = evidence(attached[0])[2]
            if clock:
                trial.mark("date_query", us)
                printed = date_second(info["stdout"])
                if printed is not None:
                    trial.mark("date_read", us)
                    if t0 + us <= t1 and printed <= t1 and printed + SECOND > t0 + us:
                        trial.mark("date_intersects", us)
                    if abs(printed - t0 - us) <= 2 * SECOND:
                        trial.mark("date_near", us)
            if disposition == "compatible":
                cnt["compatible_gap_us"] += t1 - t0
                if not info["stderr"]:
                    trial.mark("empty_stderr", us)
    alignment(cnt, samples)
    cnt["background_sessions"] += int(has_bg)
    if not has_bg:
        for suffix in ("", "_us"):
            cnt["no_background" + suffix] += cnt["compatible" + suffix]
    for suffix in ("", "_us"):
        assert cnt["detected" + suffix] == sum(cnt[k + suffix] for k in DISPOSITIONS)
        assert (
            cnt["eligible" + suffix]
            == cnt["compatible" + suffix] + cnt["short" + suffix]
        )
    assert cnt["compatible_us"] <= cnt["compatible_gap_us"] <= trial.duration
    assert sum(g for _, g in samples) <= trial.duration
    assert cnt["within60_us"] <= cnt["compatible_us"]
    return trial


def cohort(root, split):
    details = {d["id"]: d for d in lines(SOURCE / (split + "-details.jsonl"))}
    labels = tags(split)
    selected = {k: [] for k in ("S", "O")}
    codes = {SYSTEMS[k]: k for k in selected}
    for job, meta in read_ids(split):
        if job["model_name"] not in codes or category(job, meta) != "consistent":
            continue
        assert (job["agent_name"], job["agent_version"]) == ("claude-code", "2.1.354")
        row = details[job["id"]]
        assert row["grade"] == job["reward"]
        trial = Trial(
            labels.index(job["task_name"]),
            job["trial_rank"],
            job["reward"],
            row["agent_execution_us"],
        )
        blob = (
            root / "atif" / split / job["model_name"] / (job["id"] + ".json")
        ).read_bytes()
        assert sha256(blob).hexdigest() == meta["sha256"]
        doc = json.loads(blob, object_hook=discard)
        project(
            doc["steps"],
            trial,
            utc(row["agent_execution_start"]),
            utc(row["agent_execution_end"]),
        )
        selected[codes[job["model_name"]]].append(trial)
    return selected
