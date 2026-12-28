"""Check grouped outcomes in two pinned public client archives."""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signs import PRIOR, hidden_case

sys.path.insert(0, str(PRIOR / "terminal"))
import replay as tb
from normalize import process
from roster import dataset, guard
from signals import flags
from split import unpack


def longtail(folder, fold):
    tally = defaultdict(Counter)
    for panel in dataset(folder, fold):
        trials = process(panel)
        if not trials:
            continue
        for (arm, i), t in trials.items():
            rows = unpack(panel[arm, i], t)
            c = tally[arm]
            if not rows:
                c.update(structural=1, omitted_calls=t["usage"]["model_calls"])
                continue
            c.update(trials=1, calls=len(rows))
            reached = False
            marked = False
            strict = False
            for j, (s, r) in enumerate(
                zip(
                    rows[:-1],
                    (q for q in t["events"] if q["type"] == "tool_result"),
                    strict=True,
                )
            ):
                if not s.command:
                    continue
                body = r.get("content") or ""
                z = hidden_case(s.command, body, s.success, recognised=s.test)
                c.update(z)
                reached |= s.test
                strict |= bool(z["strict_adverse_ok"])
                if s.hidden:
                    marked = True
                    following = rows[j + 1 : -1]
                    changed = next(
                        (k for k, v in enumerate(following) if v.family == "write"),
                        None,
                    )
                    c.update(
                        later_write=changed is not None,
                        next_three=changed is not None and changed < 3,
                        subsequent_signal=any(q.hidden for q in following),
                        no_later=not following,
                        partial=r.get("truncated") is True,
                        mentioned=bool(s.match),
                        same=any(q.command == s.command for q in following),
                    )
                if not s.success:
                    c.update(
                        error_text=bool(body), test_error_text=bool(body) and s.test
                    )
            c.update(
                test_attempts=reached, signal_attempts=marked, strict_attempts=strict
            )
    return dict(tally)


def shell(c, r, cl):
    name = c.get("function_name")
    args = c.get("arguments") or {}
    if type(args) is not dict:
        return {}
    if name not in ({"Bash"} if cl else tb.grammar.EXEC):
        return {}
    cmd = args.get("command", args.get("cmd"))
    z = r.get("content")
    if type(z) is not str or type(cmd) is not str:
        return {"no_text": 1}
    extra = Counter()
    if cl:
        x = r.get("extra") or {}
        m = x.get("tool_result_metadata") or {}
        raw = m.get("raw_tool_result") or {}
        u = m.get("tool_use_result") or {}
        if type(u) is not dict:
            u = {}
        labels = (x.get("tool_result_is_error"), m.get("is_error"), raw.get("is_error"))
        err = any(v is True for v in labels)
        good = any(v is False for v in labels)
        interrupted = u.get("interrupted") or u.get("backgroundTaskId")
        ok = False if err else True if good and not interrupted else None
        native = bool(u.get("hiddenRunFailure"))
        original = (u.get("stdout") or "") + "\n" + (u.get("stderr") or "")
        extra.update(
            native_original=native and flags(original)[0],
            native_text=native and "hidden" in z.lower(),
            native_both=native and "hidden" in z.lower() and "fail" in z.lower(),
            native_only=native and not flags(z)[0],
            interrupted=bool(interrupted),
            opposed=err and good,
        )
        extra.update(hidden_case(cmd, z, ok, previous=native))
    else:
        head, sep, body = z.partition("Output:\n")
        code = (
            re.findall(r"(?m)^Process exited with code (-?[0-9]{1,5})$", head[:512])
            if sep
            else []
        )
        ok = (code[0] == "0") if len(code) == 1 else None
        extra.update(hidden_case(cmd, body if sep else z, ok))
    return extra


def terminal(jobs, phases, cache):
    tally = defaultdict(Counter)
    for name, task, index, grade, us, cl, steps in tb.cache(
        tb.roster(jobs, phases), cache
    ):
        c = tally[name]
        c.update(attempts=1)
        notes = Counter()
        for k in tb.positions(steps, cl):
            c["decisions"] += 1
            v = steps[k]
            calls = v.get("tool_calls") or []
            obs = (v.get("observation") or {}).get("results") or []
            req = {a.get("tool_call_id"): a for a in calls}
            out = {r.get("source_call_id"): r for r in obs}
            if not calls:
                continue
            if (
                set(req) != set(out)
                or not all(req)
                or len(req) != len(calls)
                or len(out) != len(obs)
            ):
                c["unlinked_batches"] += 1
                continue
            for idx, q in req.items():
                receipt = shell(q, out[idx], cl)
                if not receipt:
                    continue
                c.update(receipt)
                notes.update(receipt)
        c.update(
            signal_attempts=notes["test_adverse_ok"] > 0,
            native_attempts=notes["native"] > 0,
        )
    return dict(tally)


if __name__ == "__main__":
    guard()
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="method", required=True)
    m = sub.add_parser("longtail")
    m.add_argument("folder", type=Path)
    t = sub.add_parser("terminal")
    for k in ("jobs", "details", "cache"):
        t.add_argument(k, type=Path)
    a = p.parse_args()
    if a.method == "terminal":
        out = terminal(a.jobs, a.details, a.cache)
    else:
        out = {fold: longtail(a.folder, fold) for fold in ("dev", "test")}
    print(json.dumps(out, sort_keys=True, indent=1))
