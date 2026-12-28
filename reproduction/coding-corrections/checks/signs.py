"""Syntactic and outcome screens, with no shell evaluation."""

from __future__ import annotations

import re
import shlex
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "public")]
from previous import activate

PRIOR = activate()

from observe import command
from signals import COLOUR, check, flags

PIPE = re.compile(r"\|[ \t]*(?:head|tail|grep|rg|tee|sed|cat|awk)\b")
SIMPLE = re.compile(r"^[a-zA-Z0-9_@=:,./+\- ]+$")
FILTER = re.compile(r"(?:head|tail|grep|rg|cat|tee|sed|awk)\b")
SUMMARY = re.compile(
    r"(?mi)^(?:(?:\d+ \w+, ){0,3}\d+ tests?, (?:\d+ \w+, ){0,2}[1-9]\d* failures?\b|(?:[ =]*[1-9]\d* failed(?:,| |$))|FAILED! +\- +Failed: +[1-9]\d*,|test result: FAILED\.|Executed \d+ tests?, with [1-9]\d* failures?\b|--- FAIL: |FAILED \((?:failures|errors)=[1-9]\d*)"
)


def simple(cmd):
    """A small command language. Only an initial cd may precede the pipeline."""
    if type(cmd) is not str or not cmd or len(cmd) > 8192:
        return None
    work = re.sub(r"^cd +[A-Za-z0-9_@./+-]+ *&& *", "", cmd.strip(), count=1)
    if re.search(r"[\r\n;&<>$(){}\\\x00\x60]", work.replace("2>&1", "")):
        return None
    parts = [x.strip() for x in work.split("|")]
    if not 2 <= len(parts) <= 5:
        return None
    first = parts[0].removesuffix("2>&1").strip()
    if not SIMPLE.fullmatch(first) or not (check(first) or command(first) == "check"):
        return None
    for x in parts[1:]:
        if not FILTER.match(x):
            return None
        try:
            words = shlex.split(x)
        except ValueError:
            return None
        if not words or words[0] not in (
            "head",
            "tail",
            "cat",
            "grep",
            "rg",
            "tee",
            "sed",
            "awk",
        ):
            return None
    return first


def hidden_case(cmd, body, ok, *, recognised=None, previous=None):
    if type(body) is not str or type(cmd) is not str:
        return Counter()
    red, green = flags(body)
    seen = check(cmd) if recognised is None else recognised
    test = seen or command(cmd) == "check"
    pipe = bool(PIPE.search(cmd[:131072]))
    narrow = simple(cmd) is not None
    # These flags are estimates of syntax in a trace, never an execution policy.
    hit = re.search(r"\|[ \t]*(head|tail)\b", cmd[:131072])
    narrow_search = bool(
        hit and re.search(r"\|[ \t]*(?:[ef]?grep|rg)\b[^\n|]*$", cmd[: hit.start()])
    )
    right = cmd.partition("|")[2].strip()
    single = narrow and bool(
        re.fullmatch(r"(?:head|tail)(?: +(?:-[1-9]\d*|-n *[1-9]\d*))?", right)
    )
    signal = bool(SUMMARY.search(COLOUR.sub("", body[:262144])))
    good = ok is True
    c = Counter(
        n=1,
        test=test,
        strict=narrow,
        filter=pipe,
        ok=good,
        bad=ok is False,
        unknown=ok is None,
    )
    if previous is not None:
        c.update(
            native=bool(previous),
            native_and_adverse=bool(previous) and red,
            native_test=bool(previous) and test,
            native_ok=bool(previous) and good,
            native_filtered=bool(previous) and pipe,
        )
    for key, flag in (
        ("recognised", seen),
        ("test", test),
        ("strict", narrow),
        ("filtered", pipe and test),
        ("either", test or narrow),
        ("both", test and narrow),
        ("mentioned", bool(hit) and (test or narrow)),
        ("search", narrow_search and (test or narrow)),
        ("single", single),
        ("prefix", single and right.startswith("head")),
        ("suffix", single and right.startswith("tail")),
        ("merged", single and cmd.partition("|")[0].rstrip().endswith(" 2>&1")),
        ("any", True),
    ):
        if flag:
            c.update(
                {
                    key + "_" + k: v
                    for k, v in dict(
                        n=1,
                        ok=good,
                        adverse=red,
                        conflict=red and green,
                        adverse_ok=red and good,
                        summary=signal,
                        summary_ok=signal and good,
                        filtered_adverse=good and red and pipe,
                        alone=red and good and not green,
                        known_error=red and ok is False,
                        unknown=red and ok is None,
                        native=bool(previous),
                        extra=red and good and previous is False,
                    ).items()
                }
            )
    return c
