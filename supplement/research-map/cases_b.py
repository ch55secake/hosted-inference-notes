"""Independent examples for the CPython changes in cases_b.json.

Index 0 is the public reproducer, 1 a nearby passing call, and 2–11
exercise the same behavior and adjacent contracts. Import this module
normally so inspect can resolve the owners of the test descriptors.
"""

import ast
from collections import OrderedDict, UserString, deque
from functools import cached_property
from math import sqrt


def _missing(m, i):
    calls = []

    class Color(m.Enum):
        RED = 1

        @classmethod
        def _missing_(cls, value):
            calls.append(value)
            return cls.RED

    if i < 2:
        value = ("blue", 1)[i]
        return lambda: value in Color
    if i == 2:
        return lambda: Color.RED in Color
    if i == 3:
        return lambda: Color("blue") is Color.RED
    if i == 4:
        return lambda: 0 in Color
    if i == 5:
        return lambda: [] in Color
    if i == 6:
        class Shade(m.StrEnum):
            RED = "red"

            @classmethod
            def _missing_(cls, value):
                return cls(value.lower())

        return lambda: ("RED" in Shade, Shade("RED").value)
    if i == 7:
        return lambda: ("yellow" in Color, tuple(calls))
    if i == 8:
        bits = m.Flag("Bits", {"A": 1, "B": 2})
        return lambda: 3 in bits
    if i == 9:
        bits = m.IntFlag("Bits", {"A": 1, "B": 2})
        return lambda: 8 in bits
    if i == 10:
        bits = m.Flag("Bits", {"A": 1, "B": 2}, boundary=m.EJECT)
        return lambda: 8 in bits
    marks = m.Enum("Marks", {"FIRST": [1], "SECOND": [2]})
    return lambda: ([1] in marks, [3] in marks)


def _aliases(m, i):
    if i < 2:
        class Style(m.IntFlag):
            BOLD = 1
            ITALIC = 2
            BOTH = 3

        name = ("BOTH", "BOLD")[i]
        return lambda: name in dir(Style)

    base, names = (
        (m.Flag, {"LEFT": 1, "RIGHT": 2, "BOTH": 3}),
        (m.IntFlag, {"EMPTY": 0}),
        (m.Flag, {"EMPTY": 0, "FIRST": 1}),
        (m.IntFlag, {"PAIR": 3, "TRIPLE": 7}),
        (m.Flag, {"LIGHT": 1, "LAMP": 1}),
        (m.IntFlag, {"A": 1, "B": 2, "C": 3, "AB": 3, "ZERO": 0}),
        (m.Enum, {"UP": 1, "NORTH": 1}),
        (m.IntEnum, {"DOWN": 1, "SOUTH": 1}),
        (m.Flag, {"red": 1, "blue": 2, "purple": 3}),
        (m.IntFlag, {"X": 1, "Y": 2, "XY": 3}),
    )[i - 2]
    cls = base("Options", names)

    def run():
        listing = dir(cls)
        declared = tuple(name for name in listing if name in names)
        if i == 11:
            return declared, tuple(member.name for member in cls), "bit_count" in listing
        return declared

    return run


class Report:
    @cached_property
    def title(self):
        """Display title."""
        return "Report"

    @cached_property
    def summary(self):
        """Summary.

        A second line.
        """
        return "Summary"

    @property
    def owner(self):
        """Report owner."""
        return "Team"


class Draft(Report):
    @cached_property
    def title(self):
        return "Draft"

    @cached_property
    def summary(self):
        return "Draft summary"

    @cached_property
    def owner(self):
        return "Author"

    @cached_property
    def extra(self):
        return 0


class Edited(Draft):
    @cached_property
    def title(self):
        return "Edited"


class Edition(Report):
    @cached_property
    def title(self):
        """Edition title."""
        return "Edition"

    @property
    def owner(self):
        return "Editor"


class Reprint(Edition):
    @cached_property
    def title(self):
        return "Reprint"


class Combined(Draft, Edition):
    @cached_property
    def title(self):
        return "Combined"


def _cached(m, i):
    descriptor, options = (
        (Draft.title, {}),
        (Report.title, {}),
        (Edited.title, {}),
        (Edition.title, {}),
        (Reprint.title, {}),
        (Combined.title, {}),
        (Draft.summary, {}),
        (Draft.owner, {}),
        (Draft.extra, {}),
        (Edition.owner, {}),
        (Draft.title, {"fallback_to_class_doc": False}),
        (Draft.title, {"inherit_class_doc": False}),
    )[i]
    return lambda: m.getdoc(descriptor, **options)


def _typename(m, i):
    if i == 10:
        annotations = {"value": [].extend, "return": dict.fromkeys}
        return lambda: m.annotations_to_string(annotations)
    if i == 11:
        annotations = {"left": deque().pop, "right": int, "return": None}
        return lambda: m.annotations_to_string(annotations)
    value = (
        [].append,
        len,
        dict.fromkeys,
        "abc".upper,
        deque().append,
        OrderedDict.fromkeys,
        sqrt,
        int,
        type("Rows", (list,), {"__module__": "chart"})().count,
        type("Record", (), {"__module__": None}),
    )[i]
    return lambda: m.type_repr(value)


def _weak(m, i):
    def run():
        obj = UserString("a")
        items = m.WeakSet([obj])
        if i < 2:
            items &= [obj]
            if i == 0:
                del obj
        elif i == 2:
            items.intersection_update(map(UserString, "a"))
        elif i == 3:
            items.intersection_update([])
        elif i == 4:
            items &= items
            del obj
        elif i == 5:
            other = UserString("b")
            items.add(other)
            items.intersection_update([other, obj])
            del other
        elif i == 6:
            items ^= map(UserString, "b")
        elif i == 7:
            items.symmetric_difference_update(map(UserString, "abc"))
        elif i == 8:
            other = UserString("b")
            items ^= [other, other]
        elif i == 9:
            items ^= items
        elif i == 10:
            items = items.symmetric_difference(map(UserString, "b"))
        else:
            items.symmetric_difference_update([obj, obj])
        return len(items), tuple(sorted(map(str, items)))

    return run


def _braces(m, i):
    spec = ("{>3", "*>3", "}<4", "{^9", "}>2", "{>5", "{>", "}<", "{>4", "^5", ">6", "}<6")[i]
    parts = [ast.Constant(spec)]
    if i in (6, 7):
        parts.append(ast.FormattedValue(ast.Name("width", ast.Load()), -1, None))
    fmt = ast.JoinedStr(parts)
    value = ast.Constant(7)
    if i in (4, 5, 9):
        node = ast.TemplateStr([ast.Interpolation(value, "7", -1, fmt)])
    else:
        field = ast.FormattedValue(value, ord("r") if i == 8 else -1, fmt)
        values = [field]
        if i in (10, 11):
            values = [ast.Constant("{n="), field, ast.Constant("}")]
        node = ast.JoinedStr(values)
    return lambda: m.Unparser().visit(node)


_BUILDERS = {
    "b_missing": _missing,
    "b_aliases": _aliases,
    "b_cached": _cached,
    "b_typename": _typename,
    "b_weak": _weak,
    "b_braces": _braces,
}


def example(key, m, i):
    """Build a zero-argument call against the supplied library module."""
    if not 0 <= i < 12:
        raise IndexError(i)
    return _BUILDERS[key](m, i)
