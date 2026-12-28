"""Format a frozen public row replacement with optional visible adjacent context."""

from itertools import groupby
import re


def payload(visible, operations, neighbors=0):
    """The only source input is a mapping (relative path, 1-based row) -> text."""
    if type(neighbors) is not int or not 0 <= neighbors <= 3 or not operations:
        raise ValueError("bad arguments")
    out = ["*** Begin Patch"]
    for path, ops in groupby(sorted(operations), key=lambda c: c[0]):
        if not re.fullmatch(r"[a-zA-Z0-9_@.+/-]+", path) or any(
            p in ("", ".", "..") for p in path.split("/")
        ):
            raise ValueError("bad path")
        out.append("*** Update File: " + path)
        parts = list(ops)
        prev = 0
        for k, (_, i, j, change) in enumerate(parts):
            if not 0 < prev + 1 <= i <= j or not change or "\r" in change:
                raise ValueError("bad row interval")
            stop = parts[k + 1][1] if k + 1 < len(parts) else j + neighbors + 1
            a, b = i, j
            while i - a < neighbors and a > prev + 1 and (path, a - 1) in visible:
                a -= 1
            while b - j < neighbors and b + 1 < stop and (path, b + 1) in visible:
                b += 1
            out.append("@@")
            out.extend(" " + visible[path, t] for t in range(a, i))
            out.extend("-" + visible[path, t] for t in range(i, j + 1))
            out.extend("+" + v for v in change.split("\n"))
            out.extend(" " + visible[path, t] for t in range(j + 1, b + 1))
            prev = b
    if not all("\0" not in t and "\r" not in t and "\n" not in t for t in out):
        raise ValueError("bad text row")
    return "\n".join(out + ["*** End Patch"])
