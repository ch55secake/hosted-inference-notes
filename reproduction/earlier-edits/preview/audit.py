"""A second pass over raw result positions, independent of the scheduling code."""

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "transfer")]
from extract import VISIBLE, extract
from normalize import process
from roster import dataset, guard


def selected(row, t):
    ev = t["evaluation"]
    body = row["model_patch"]
    return bool(
        body
        and row["initial_statement_matches_release"]
        and row["resolved"] in (0, 1)
        and ev["evaluation_matches_selected"]
        and ev["task_version"]
        and hashlib.sha256(body.encode("utf-8")).hexdigest()
        == row["candidate_patch_sha256"]
        and t["normalization"].get("model_patch_changed_by_redaction") is False
    )


def count(row, t):
    out = Counter()
    events = t["events"]
    order = "".join(
        dict(
            prompt="P",
            assistant_message="A",
            tool_call="C",
            tool_result="R",
            final_message="F",
        ).get(e["type"], "X")
        for e in events
    )
    if not re.fullmatch("P(?:(?:A|F)?C?R)*(?:A|F)?C", order):
        return out
    n = order.count("R")
    assert t["usage"]["model_calls"] == n + 1
    if not selected(row, t):
        return out
    out["known"] += 1
    patch = row["model_patch"]
    capture = patch.encode()
    raw = []
    positions = []
    slots = {}
    merged = []
    found = set()
    full = extract(patch)
    supported = bool(full and b"".join(b.text.encode() for b in full) == capture)
    if supported:
        out.update(standard=1)
    slot = 0
    for i, e in enumerate(events):
        if e["type"] != "tool_result":
            continue
        slot += 1
        if order[i - 1] != "C":
            continue
        call = events[i - 1]
        assert e["tool_call_id"] == call["tool_call_id"]
        text = e.get("content")
        if (
            e.get("status") != "success"
            or e.get("error")
            or e.get("exit_code") not in (None, 0)
            or e.get("truncated")
            or e.get("omitted_reason")
            or not isinstance(text, str)
        ):
            continue
        if capture in text.encode():
            raw.append(n - slot)
        inp = call.get("input")
        if (
            call.get("tool") != "bash_terminal"
            or type(inp) is not dict
            or sorted(inp) != ["command"]
            or not VISIBLE.search(inp["command"])
        ):
            continue
        got = extract(text)
        if not got:
            continue
        positions.append((n - slot, b"".join(x.text.encode() for x in got)))
        for b in got:
            slots[b.path.encode()] = b.text.encode()
            found.add(b.text.encode())
        merged.append((n - slot, b"".join(v for k, v in sorted(slots.items()))))
    # Split the submitted artifact independently, without matching on path alone.
    if supported:
        chunks = re.split(rb"(?m)(?=^diff --git )", capture)[1:]
        assert chunks and tuple(chunks) == tuple(b.text.encode() for b in full)
        out.update(all_seen=all(part in found for part in chunks))
    if raw:
        out.update(literal_hit=1, literal_extra=max(raw), literal_lead=max(raw) > 0)
    for kind, stream in [
        ("first", positions[:1]),
        ("all", positions),
        ("merged", merged),
    ]:
        out[kind + "_known_jobs"] += len(set(v for _, v in stream))
        for lead, body in stream:
            if body == capture:
                assert supported and all(b.text.encode() in found for b in full)
                out[kind + "_hit"] += 1
                out[kind + "_extra"] += lead
                out[kind + "_lead"] += lead > 0
                out[kind + "_pass_hit"] += int(row["resolved"])
                break
    return out


def audit(base, fold):
    expected = json.loads((HERE / (fold + ".json")).read_bytes())
    z = defaultdict(Counter)
    for panel in dataset(base, fold):
        trials = process(panel)
        if trials is None:
            continue
        for key, t in trials.items():
            c = count(panel[key], t)
            z[key[0]].update(c)
            z["both"].update(c)
    for key, c in z.items():
        ref = expected[key]
        for name in ["known", "standard", "all_seen"]:
            assert c[name] == ref["scope" if name == "known" else "files"][name]
        for r in ("first", "all", "merged", "literal"):
            for field in ("hit", "lead", "extra") + (
                ("pass_hit", "known_jobs") if r != "literal" else ()
            ):
                assert c[r + "_" + field] == ref[r][field], (key, r, field)
    print(fold, "raw positions, distinct workloads and section bounds agree")


if __name__ == "__main__":
    guard()
    for fold in ("dev", "test"):
        audit(Path(sys.argv[1]), fold)
