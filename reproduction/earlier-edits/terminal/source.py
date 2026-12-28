"""Optional input readers for already downloaded public job and detail data."""

import json
from datetime import datetime

JOBS = {
    "claude-sonnet-5-6": "5559045d-9e34-59e4-b0cf-ef4825aa86b0",
    "claude-opus-5-6": "2415032e-4962-550f-8fb8-3ca5264efa13",
    "gpt-6.3-astra": "4b30c4e8-e97e-5c34-9e4f-05dfc27246f6",
}


def records(root):
    if root.is_file():
        yield from map(json.loads, root.read_bytes().splitlines())
        return
    for model, key in JOBS.items():
        doc = json.loads((root / (key + ".json")).read_bytes())
        items = doc["items"]
        assert doc["total_pages"] == 1 and len(items) == 330
        for r in items:
            assert (r["job_id"], r["model_name"]) == (key, model)
            yield r


def phase(detail, uid, model, label, grade):
    assert detail["id"] == uid
    if "agent_execution_us" in detail:
        assert detail["grade"] == grade
        return detail["agent_execution_us"]
    assert detail["job_visibility"] == "public"
    assert detail["job_id"] == JOBS[model] and detail["task_name"] == label
    assert detail["verifier_result"]["rewards"]["reward"] == grade
    times = detail["agent_execution"]
    start, end = (
        datetime.fromisoformat(times[k]) for k in ("started_at", "finished_at")
    )
    assert start.tzinfo and end.tzinfo and end > start
    delta = end - start
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def durations(root, groups):
    if root.is_file():
        out = {}
        for s in root.read_bytes().splitlines():
            r = json.loads(s)
            assert r["id"] not in out
            out[r["id"]] = r["agent_execution_us"]
        return out
    out = {}
    base = root.resolve(strict=True)
    for (label, model), pairs in groups.items():
        for uid, grade in pairs:
            p = base / model / (uid + ".json")
            assert p.resolve() == p and p.is_file()
            out[uid] = phase(json.loads(p.read_bytes()), uid, model, label, grade)
    return out
