"""Check the cost of making the conditional schema available on parallel tasks."""

from pathlib import Path
import json
import re
import sys

if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit("Use python3 -ISB")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from crossover import cases, fixture, invoke, without_tool, width_of


def canonical(doc):
    first, *tail = doc["messages"]
    text, count = re.subn(
        r"/private/tmp/hin-wire-[a-zA-Z0-9_-]{8}(?=/)",
        "/private/tmp/hin-wire-abcdefgh",
        first["content"],
    )
    assert first["role"] == "system" and count == 3
    return dict(doc, messages=[dict(first, content=text), *tail])


def one(m, label, offset, long_active):
    plan, src, e = fixture(m, offset, long_active)
    (a, raw), (b, extra) = [invoke(k, src, plan) for k in ("parallel", "available")]
    assert a[1:] == b[1:]
    same = []
    delta = []
    for p, q in zip(raw, extra, strict=True):
        reduced = without_tool(q)
        same.append(canonical(p) == canonical(reduced))
        delta.append(width_of(q) - width_of(reduced))
    return dict(
        width=m,
        group=label,
        long_active=long_active,
        same=same,
        definition=delta,
        parallel=a[0]["request_body"],
        available=b[0]["request_body"],
    )


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["smoke"]):
        raise SystemExit("Use no options for 29 pairs or smoke for one.")
    for args in cases():
        print(json.dumps(one(*args), sort_keys=True), flush=True)
        if sys.argv[1:]:
            break
