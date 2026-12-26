"""Shared text-free ledger format and checks. Reading a ledger runs no task."""

import hashlib
import json
from pathlib import Path

from rule import POLICIES, clean, plan

HERE = Path(__file__).resolve().parent
GATE = HERE.parent / "research-gate"
ROUTING = HERE.parent / "research-colab" / "routing.json"
N = 384


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest() if text is not None else None


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rows(path):
    return [json.loads(r) for r in path.read_bytes().splitlines()]


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":"), sort_keys=True)


def verify(path):
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled")
    for entry in path.read_text().splitlines():
        expected, name = entry.split()
        target = (path.parent / name).resolve()
        if not target.is_relative_to(HERE.parent) or digest(target) != expected:
            raise ValueError(f"Unrecognized input file {name}")


def membership():
    verify(HERE / "frozen.sha256")
    verify(GATE / "frozen.sha256")
    manifest = json.loads((GATE / "membership.json").read_text())
    assert len({v[0] for v in manifest["items"]}) == len(manifest["items"]) == N
    assert len({v[1] for v in manifest["items"]}) == N
    return manifest


def us(ms):
    return round(1000 * ms)


def search_record(s):
    return {
        "n": s["n"],
        "sha": s["sha"],
        "examined": s["examined"],
        "runs": s["runs"],
        "timeouts": s["timeouts"],
        "outer": s["worker_timeout"],
        "aborted": s["aborted"],
        "wall_us": us(s["wall_ms"]),
    }


def confirmation_record(c):
    if c is None:
        return None
    return {
        "green": c["green"],
        "same": c["same"],
        "valid": c["valid"],
        "sha": c["sha"],
        "wall_us": us(c["check_ms"]),
    }


def schedule(record, policy, *, prefix=False):
    return plan(
        policy, record["search"], record["drop"], record["probe"], prefix=prefix
    )


def skipped(record):
    return [k for k in POLICIES if schedule(record, k).skip(record["confirm"])]


def natural(v):
    return type(v) is int and v >= 0


def check_digest(value):
    assert isinstance(value, str) and len(value) == 64
    assert bytes.fromhex(value).hex() == value


def check_search(s):
    assert set(s) == {
        "n",
        "sha",
        "examined",
        "runs",
        "timeouts",
        "outer",
        "aborted",
        "wall_us",
    }
    assert natural(s["n"]) and s["n"] <= 192
    if s["n"]:
        check_digest(s["sha"])
    else:
        assert s["sha"] is None
    assert natural(s["wall_us"]) and s["wall_us"] > 0
    assert type(s["outer"]) is bool and type(s["aborted"]) is bool
    assert not s["outer"] or s["aborted"]
    assert not s["aborted"] or s["n"] == 0
    assert natural(s["timeouts"]) or (s["outer"] and s["timeouts"] is None)
    for k in ("examined", "runs"):
        assert natural(s[k]) or (not s["n"] and s[k] is None)
    assert s["n"] <= (s["examined"] or 0) <= 192
    assert 2 * s["n"] <= (s["runs"] or 0) <= 2 * (s["examined"] or 0)


def check_probe(p):
    fields = {"outer", "wall_us"}
    assert type(p["outer"]) is bool and natural(p["wall_us"]) and p["wall_us"] > 0
    if p["outer"]:
        assert set(p) == fields
        return
    counters = {"n", "classes", "splits", "tried", "probes", "timeouts"}
    assert set(p) == fields | counters
    assert all(natural(p[k]) for k in counters)
    assert p["classes"] <= p["n"] <= p["tried"] <= 192
    assert p["splits"] <= p["probes"] <= 32
    assert bool(p["n"]) == bool(p["classes"])


def check_record(r):
    assert set(r) == {"id", "search", "confirm", "drop", "probe", "skip"}
    assert natural(r["id"])
    s = r["search"]
    check_search(s)
    ambiguous = clean(s) and s["n"] > 1
    assert len(r["drop"]) == (4 if ambiguous else 0)
    for trial in r["drop"]:
        check_search(trial)
    assert (r["probe"] is not None) == ambiguous
    if ambiguous:
        check_probe(r["probe"])
    c = r["confirm"]
    assert (c is not None) == (clean(s) and s["n"] > 0)
    if c is not None:
        assert set(c) == {"same", "sha", "green", "valid", "wall_us"}
        assert natural(c["wall_us"]) and c["wall_us"] > 0
        assert all(type(c[k]) is bool for k in ("same", "green", "valid"))
        assert not c["green"] or c["valid"]
        check_digest(c["sha"])
        if c["sha"] == s["sha"]:
            assert c["same"]
    assert r["skip"] == skipped(r)
    assert ("guard" in r["skip"]) == schedule(r, "guard", prefix=True).skip(c)


def load_decisions():
    verify(HERE / "seal.sha256")
    manifest = membership()
    receipt = json.loads((HERE / "choices.json").read_text())
    routing = json.loads(ROUTING.read_text())
    decisions = rows(HERE / "choices.jsonl")
    assert len(decisions) == N == receipt["starts"]
    assert receipt["tasks_sha"] == manifest["tasks_sha"]
    assert receipt["held_sha"] == routing["local"]["digest"]
    assert receipt["decisions_sha"] == digest(HERE / "choices.jsonl")
    assert receipt["protocol_sha"] == digest(HERE / "frozen.sha256")
    for member, old, r in zip(
        manifest["items"], routing["choices"], decisions, strict=True
    ):
        check_record(r)
        assert r["id"] == member[0] == old["id"]
        assert old["request"] == ("unique" not in r["skip"])
        expected = r["confirm"]["sha"] if "unique" in r["skip"] else None
        assert old["confirmed_sha"] == expected
    assert receipt["skips"] == {
        k: sum(k in r["skip"] for r in decisions) for k in POLICIES
    }
    return decisions
