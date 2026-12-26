"""A fixed choice made at receipt and three explicit prefix-cache schedules."""

from codec import ALL, BLOB, BOUND, DIAGNOSTIC, LITERAL

FREE = ("native", *LITERAL)
RANGE = ("span", "span_splice")
POLICIES = {
    "free": FREE,
    "range": RANGE,
    "guard": ("native", *RANGE),
    "added": (*FREE, *RANGE),
    "rich": BOUND,
    "menu": (*FREE, *BOUND),
    "payload": BLOB,
    "unbound": DIAGNOSTIC,
}


def choices(entries, raw_mismatch):
    # The minimum uses only the wrapped Qwen assistant length, in declared
    # order on ties. Keep that choice for all denominators and price models.
    sizes = dict(zip(ALL, entries, strict=True))
    decisions = {name: name for name in ALL}
    for name, options in POLICIES.items():
        decisions[name] = min(options, key=lambda option: sizes[option][0])
    decisions["safe_short"] = "native" if raw_mismatch else "shortened"
    return decisions


def savings(future, prelude, header, delta, lost):
    """Return savings in tokens or tenths of weighted units per event.

    delta is the native retained assistant length minus the alternative's.
    lost counts unmatched generated tokens through the stop marker. All
    packets change the original prefix immediately following the header.
    """
    zero = dict.fromkeys(
        ("traffic", "warm10", "generated10", "late10", "lost", "late_lost"), 0
    )
    if not future or (not delta and not lost):
        return zero
    assert lost > 0
    traffic = future * delta
    warm10 = (9 + future) * delta
    late_lost = lost + 1 + prelude + header if future >= 2 else 0
    return {
        "traffic": traffic,
        "warm10": warm10,
        "generated10": warm10 - 9 * lost,
        "late10": (future - 1) * delta - 9 * late_lost,
        "lost": lost,
        "late_lost": late_lost,
    }
