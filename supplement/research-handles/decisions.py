"""Exact label syntax with a separate sensitivity for one wrapper."""

import re


def read(text, relaxed=False):
    raw = text.strip()
    if relaxed:
        if outer := re.fullmatch(r"```(?:text|json)?[ \t]*\r?\n([^\n]+)\r?\n```", raw):
            raw = outer.group(1).strip()
        elif len(raw) >= 3 and raw[0] == raw[-1] and raw[0] in ("`", '"', "'"):
            raw = raw[1:-1]
    return raw if re.fullmatch(r"(?:[A-Z]{1,3}|[1-9][0-9]{0,6}|\?)", raw) else None
