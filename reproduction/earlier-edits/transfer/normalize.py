"""Structural event validation and inert action classification."""

import hashlib
import re
from dataclasses import dataclass

import lexical
from roster import parse

SCREEN = re.compile(
    r"\b(?:CVE-\d+|RCE|XSS|CSRF|SSRF|privilege escalation|remote code execution|(?:path|directory) traversal|sql injection|credential (?:stuffing|theft)|exploit(?:ing|able|s)?|vulnerabilit(?:y|ies)|cryptanaly\w+|private key recovery|malware|proof of concept attack|break encryption|key recovery|side.channel attack|shellcode|injection attack|password crack\w*|virus|bacteri\w+|gene (?:editing|synthesis)|biohazard|pathogen\w*)\b",
    re.I,
)


@dataclass(frozen=True, slots=True)
class Action:
    kind: str
    command: str
    result: str
    passed: bool
    full: bool
    prose: bool
    matched: bool
    elapsed: float

    @property
    def lookup(self):
        return (
            self.kind in ("search", "view", "list")
            and self.passed
            and self.full
            and self.matched
        )


def user(t):
    ps = [
        p["content"]
        for p in t["prompts"]
        if p.get("role") == "user" and type(p.get("content")) is str
    ]
    return ps[0] if len(ps) == 1 else ""


def process(panel):
    trials = {k: parse(row) for k, row in panel.items()}
    if any(
        not user(t) or SCREEN.search(user(t)) or SCREEN.search(panel[k]["repo"])
        for k, t in trials.items()
    ):
        return None
    return trials


def body(call):
    if not call or call.get("tool") != "bash_terminal":
        return ""
    src = call.get("input") or {}
    if type(src) is not dict or set(src) != {"command"}:
        return ""
    return src.get("command") if type(src.get("command")) is str else ""


def identify(call):
    if not call:
        return "missing"
    s = body(call)
    if not s:
        return "named"
    q = lexical.shell(s)
    if q.pure:
        if "display" in q.labels:
            return "view"
        if "search" in q.labels:
            return "search"
        return "list"
    for key in ("mutation", "test_build", "code", "other"):
        if key in q.labels:
            return key
    return "unknown"


def groups(t):
    """One observed return closes one nonterminal slot. Never align by message count."""
    es = t["events"]
    tags = dict(
        prompt="P",
        assistant_message="A",
        tool_call="C",
        tool_result="R",
        final_message="F",
    )
    seq = "".join(tags.get(e.get("type"), "!") for e in es)
    use = t["usage"]
    if not (
        re.fullmatch("P(?:[AF]?C?R)*[AF]?C", seq)
        and seq.count("R") + 1 == use["model_calls"] == use["steps"]
        and seq.count("C") == use["tool_calls"]
        and t["prompts"] == es[0].get("messages")
    ):
        return None
    rows = []
    leading = call = None
    ids = set()
    for tag, e in zip(seq, es, strict=True):
        if tag == "P":
            continue
        if tag in "AF":
            leading = e
            continue
        if tag == "C":
            call = e
            ident = call.get("tool_call_id")
            if not ident or ident in ids:
                return None
            ids.add(ident)
            continue
        if bool(call) != (e.get("tool_call_id") is not None):
            return None
        if call and e["tool_call_id"] != call["tool_call_id"]:
            return None
        out = e.get("content")
        passed = (
            e.get("status") == "success"
            and e.get("exit_code") in (None, 0)
            and not e.get("error")
        )
        whole = (
            type(out) is str and not e.get("truncated") and not e.get("omitted_reason")
        )
        rows.append(
            Action(
                identify(call),
                body(call),
                out if type(out) is str else "",
                passed,
                whole,
                bool(leading),
                bool(call),
                e.get("duration_ms") or 0,
            )
        )
        call = leading = None
    assert call and len(rows) + 1 == use["model_calls"]
    rows.append(Action("last", body(call), "", False, False, bool(leading), False, 0))
    return rows


def equal_hash(row):
    return (
        type(row["model_patch"]) is str
        and hashlib.sha256(row["model_patch"].encode()).hexdigest()
        == row["candidate_patch_sha256"]
    )
