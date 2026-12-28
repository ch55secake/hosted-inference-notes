"""The only two source files and compiler settings admitted to this experiment."""

from __future__ import annotations

import hashlib
import json


def encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


POLICY = "prices.ts"
CONTRACT = "contract.ts"
NOTE = "guide.md"
CONFIG = "tsconfig.json"
START = "const rates = { single: 19, family: 32, group: 55 } as const\n"
GOOD = "const rates = { single: 20, family: 35, group: 60 } as const\n"
ERROR = "const rates = { single: 20, family: 35, group: 65 } as const\n"
EXPECT = "const expected: { single: 20, family: 35, group: 60 } = rates\n"
ALT = "const expected: { single: 20, family: 35, group: 65 } = rates\n"
INFO = "The single ticket costs 19. The family pass costs 32 and the group pass costs 55.\n"
DOC = "The single ticket costs 20. The family pass costs 35 and the group pass costs 60.\n"
OPTIONS = (
    encode(
        dict(
            compilerOptions=dict(
                target="ES2022",
                lib=["ES2022"],
                module="ESNext",
                strict=True,
                noEmit=True,
                types=[],
                skipLibCheck=True,
            ),
            files=[POLICY, CONTRACT],
        )
    ).decode()
    + "\n"
)
DEFAULTS = (
    encode(
        dict(
            compilerOptions=dict(
                target="ES2022", module="ESNext", strict=True, noEmit=True, types=[]
            ),
            files=[POLICY, CONTRACT],
        )
    ).decode()
    + "\n"
)
ORIGINAL = {POLICY: START, CONTRACT: EXPECT, NOTE: INFO, CONFIG: OPTIONS}
SAFE = {
    POLICY: (START, GOOD, ERROR),
    CONTRACT: (EXPECT, ALT),
    NOTE: (INFO, DOC),
    CONFIG: (OPTIONS, DEFAULTS),
}
READ = (POLICY, CONTRACT, CONFIG)


def validator(image):
    data = {k: image[k] for k in READ}
    if any(v not in SAFE[k] for k, v in data.items()):
        raise ValueError("outside the fixed study")
    return data


def identity(image):
    return digest(encode(validator(image)))


def accepts(image):
    return (image[POLICY], image[CONTRACT]) in ((GOOD, EXPECT), (ERROR, ALT))


def fragment(name, old, new):
    if not all(v.endswith("\n") and v.count("\n") == 1 for v in (old, new)):
        raise ValueError("one row")
    return "*** Update File: " + name + "\n@@\n-" + old + "+" + new


def fixture(case):
    if case not in (
        "direct",
        "reverse",
        "dependent",
        "rescue",
        "diagnostic",
        "rejected",
        "drift",
    ):
        raise ValueError("unknown condition")
    a = ERROR if case in ("diagnostic", "rescue") else GOOD
    b = CONTRACT if case in ("dependent", "rescue") else NOTE
    c = ALT if b == CONTRACT else DOC
    first = fragment(POLICY, START, a)
    second = fragment(b, INFO if b == NOTE else EXPECT, c)
    if case == "reverse":
        first, second = second, first
    if case == "rejected":
        second = fragment(NOTE, "missing line\n", c)
    final = ORIGINAL | {POLICY: a, b: c}
    if case == "rejected":
        final = ORIGINAL.copy()
    if case == "drift":
        final[CONTRACT] = ALT
    patch = "*** Begin Patch\n" + first + second + "*** End Patch"
    data = encode({"patchText": patch}).decode()
    pivot = (
        len(
            encode(
                {"patchText": "*** Begin Patch\n" + first + "*** Update File: "}
            ).decode()
        )
        - 2
    )
    assert data[:pivot].endswith("*** Update File: ")
    return patch, data[:pivot], data[pivot:], final


def preview(text, start=ORIGINAL):
    """Recognize exact full-file sections using only a fragment seen so far.
    An unclosed last section produces no new evidence. No filesystem access.
    """
    if not isinstance(text, str) or len(text) > 4096:
        return None
    try:
        full = text.endswith('"}')
        doc = json.loads(text if full else text + '"}')
        if not isinstance(doc, dict) or set(doc) != {"patchText"}:
            return None
        if encode(doc).decode() != (text if full else text + '"}'):
            return None
        p = doc["patchText"]
        if not isinstance(p, str) or not p.startswith("*** Begin Patch\n"):
            return None
        rest = p.removeprefix("*** Begin Patch\n")
        state = dict(start)
        names = set()
        while rest:
            if full and rest == "*** End Patch":
                return validator(state) if POLICY in names else None
            if not full and rest == "*** Update File: ":
                return validator(state) if POLICY in names else None
            hit = None
            for name in [POLICY, CONTRACT, NOTE]:
                if name in names:
                    continue
                for body in SAFE[name]:
                    if body == start[name]:
                        continue
                    piece = fragment(name, start[name], body)
                    if rest.startswith(piece):
                        hit = name, body, len(piece)
            if hit is None:
                return None
            name, body, n = hit
            names.add(name)
            state[name] = body
            rest = rest[n:]
    except (ValueError, KeyError, TypeError, UnicodeError, RecursionError):
        return None
    return None
