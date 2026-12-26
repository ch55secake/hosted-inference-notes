"""Independent behavioral examples for CPython 3.15.3.

Each call receives a fresh module. The caller records exception types and messages.
"""
from functools import wraps
import re
from types import CellType, SimpleNamespace


# Input in [main] unless a complete file starts with another section.
_BLANK = {
    "tail after flag": "ready\nout=${ready} done",
    "embedded flag": "ready\nout=head${ready}tail",
    "repeated flags": "ready\nbusy\nout=${ready}${busy}-${ready}",
    "flag and value": "ready\nx=43\nout=${x}|${ready}${x}",
    "flag before dollar": "ready\nout=${ready}$$${ready}END",
    "case folded": "Enabled\nout=<${ENABLED}>",
    "qualified local": "ready\nout=<${main:ready}>",
    "other section": "[alt]\nflag\n[main]\nout=a${alt:flag}b",
    "default inherited": "[DEFAULT]\nflag\n[main]\nout=a${flag}b",
    "default shadowed": "[DEFAULT]\nflag=Y\n[main]\nflag\nout=${flag}x",
    "nested local": "flag\ninner=(${flag})\nout=[${inner}]",
    "nested remote": "[alt]\nflag\nx=${flag}A\n[main]\nflag=B\nout=${alt:x}${flag}",
    "vars override": "flag=Y\nout=:${flag}:",
    "section items": "flag\nx=2\nout=${flag}-${x}",
    "direct blank": "out",
    "empty string": "ready=\nout=[${ready}]",
    "zero text": "n=0\nout=[${n}]",
    "escaped reference": "flag\nout=$${flag}",
    "raw reference": "ready\nout=${ready}",
    "missing after flag": "flag\nout=${flag}${absent}",
    "malformed after flag": "flag\nout=${flag}$?",
    "recursive after flag": "flag\nout=${flag}${out}",
    "missing section": "flag\nout=${absent:flag}",
}


def _blank(m, label):
    config = m.ConfigParser(allow_no_value=True, interpolation=m.ExtendedInterpolation())
    source = _BLANK[label]
    config.read_string(source if source.startswith("[") else "[main]\n" + source)
    if label == "vars override":
        return config.get("main", "out", vars={"flag": None})
    if label == "section items":
        return tuple(config.items("main")), config["main"]["flag"]
    if label == "raw reference":
        return config.get("main", "out", raw=True)
    return config["main"]["out"]


def _parser(m, **kwargs):
    return m.ArgumentParser(
        prog="tool", color=False, add_help=False, exit_on_error=False, **kwargs
    )


class _ActionToken:
    def __str__(self):
        return "token"

    def __repr__(self):
        return "<special token>"


_BAD_ACTIONS = {
    "misspelling": "apend",
    "empty": "",
    "both quote styles": "don't \"run\"",
    "braces": "{action_class!r}",
    "newline": "new\nline",
    "nonascii": "arrêt",
    "integer": 42,
    "bytes": b"store",
    "tuple": ("collect", 2),
    "custom repr": _ActionToken(),
    "positional": "no-positional",
    "group": "no-group",
    "exclusive group": "no-exclusive",
    "registered bad target": "alias",
}
_ACTION = [
    *_BAD_ACTIONS, "unhashable", "registered action", "normal count",
    "default action", "invalid positional action", "invalid type",
]


def _action(m, label):
    parser = _parser(m)
    target = parser
    if label == "group":
        target = parser.add_argument_group("Modes")
    elif label == "exclusive group":
        target = parser.add_mutually_exclusive_group()
    elif label == "registered bad target":
        parser.register("action", "alias", 35)
    if label in _BAD_ACTIONS:
        name = "path" if label == "positional" else "--flag"
        return target.add_argument(name, action=_BAD_ACTIONS[label]).dest
    if label == "unhashable":
        return parser.add_argument("-p", action=["bad"]).dest
    if label == "registered action":
        parser.register("action", "alias", m.BooleanOptionalAction)
        parser.add_argument("--cache", action="alias")
        return vars(parser.parse_args(["--no-cache"]))
    if label == "normal count":
        parser.add_argument("-v", action="count")
        return vars(parser.parse_args(["-vv"]))
    if label == "default action":
        parser.add_argument("word", action=None)
        return vars(parser.parse_args(["oak"]))
    if label == "invalid positional action":
        return parser.add_argument("word", action="store_true").dest
    if label == "invalid type":
        return parser.add_argument("--digit", action="store", type="bogus").dest
    raise KeyError(label)


_ALIGN = [
    "short counter", "long switch", "aliases", "positional", "choices", "value",
    "optional value", "pair", "multiple widths", "section", "nested section",
    "wrapped prose", "raw lines", "hidden option", "header without help",
    "wide header", "capped column", "subcommands", "subcommand aliases",
    "plain text", "empty group",
]
_SGR = re.compile(r"\x1b\[[0-9;]*m")


def _strip_sgr(text):
    return _SGR.sub("", text)


def _align(m, label):
    parser = _parser(m)
    cls = m.RawTextHelpFormatter if label == "raw lines" else m.HelpFormatter
    width = 37 if label == "wrapped prose" else 72
    cap = 9 if label == "capped column" else 27
    fmt = cls("tool", width=width, max_help_position=cap, indent_increment=3)
    # Pin both caches to bypass terminal detection, environment, and global theme.
    if label != "plain text":
        fmt._set_color(True)
        fmt._cached_theme = SimpleNamespace(
            short_option="\x1b[31m", long_option="\x1b[1;36m", heading="\x1b[35m",
            reset="\x1b[0m", action="\x1b[32m", label="\x1b[33m",
            prog_extra="\x1b[34m", interpolated_value="\x1b[1;37m",
        )
        fmt._cached_decolor = _strip_sgr

    def add(*names, help="use this mode", **opts):
        fmt.add_argument(parser.add_argument(*names, help=help, **opts))

    depth = {"section": 1, "nested section": 2, "empty group": 1}.get(label, 0)
    for heading in ("Options", "Extras")[:depth]:
        fmt.start_section(heading)
    if label == "long switch":
        add("--force", action="store_true")
    elif label == "aliases":
        add("-t", "--test", action="store_true")
    elif label == "positional":
        add("input", metavar="FILE")
    elif label == "choices":
        add("tone", choices=("red", "blue"))
    elif label == "value":
        add("-s", "--size", metavar="N")
    elif label == "optional value":
        add("--name", nargs="?", metavar="ID")
    elif label == "pair":
        add("-p", nargs=2, metavar=("X", "Y"))
    elif label == "multiple widths":
        add("-v", action="count")
        add("--input", metavar="PATH")
        add("file")
    elif label == "wrapped prose":
        add("-q", action="store_true", help="Reduce output to one short line for each file read.")
    elif label == "raw lines":
        add("-q", action="store_true", help="First line\n  second line")
    elif label == "hidden option":
        add("--long-hidden-option", help=m.SUPPRESS)
        add("-a", action="store_true")
    elif label == "header without help":
        add("--quiet", action="store_true", help=None)
        add("-v", action="count")
    elif label in ("wide header", "capped column"):
        name = "--long-option-past-the-column" if label == "wide header" else "--seven"
        add(name, action="store_true")
        add("-v", action="count")
    elif label in ("subcommands", "subcommand aliases"):
        commands = parser.add_subparsers(metavar="CMD", prog="tool", help="choose a mode")
        aliases = ["ls"] if label == "subcommand aliases" else []
        commands.add_parser("list", aliases=aliases, help="show files", color=False)
        commands.add_parser("open", help="open file", color=False)
        fmt.add_argument(commands)
    elif label != "empty group":
        add("-v", action="count")
    for _ in range(depth):
        fmt.end_section()
    result = fmt.format_help()
    return _strip_sgr(result), tuple(_SGR.findall(result))


_SUPPRESS = [
    "omitted int", "omitted tracked", "parser default", "existing namespace",
    "optional const", "const keeps default", "append const", "two omitted",
    "required then omitted", "option then omitted", "intermixed", "known args",
    "explicit value", "invalid value", "ordinary default", "ordinary const",
    "invalid default", "integer default", "none default", "equal distinct string",
    "provided sentinel text", "star", "option absent",
]


def _suppress(m, label):
    calls = []

    def convert(value):
        calls.append(value)
        return "read:" + value

    parser = _parser(m, argument_default=m.SUPPRESS if label == "parser default" else None)
    argv = []
    namespace = None
    opts = dict(nargs="?", type=convert, default=m.SUPPRESS)
    name = "count"
    if label in ("omitted int", "explicit value", "invalid value", "ordinary default",
                 "invalid default", "integer default", "none default"):
        opts["type"] = int
    if label == "parser default":
        del opts["default"]
    elif label == "existing namespace":
        namespace = m.Namespace(count=19)
    elif label in ("optional const", "const keeps default", "append const",
                   "ordinary const", "option absent"):
        name = "--count"
        opts["const"] = m.SUPPRESS
        if label != "option absent":
            argv = [name]
        if label == "const keeps default":
            opts["default"] = 7
        if label == "append const":
            opts["action"] = "append"
        if label == "ordinary const":
            opts.update(type=int, const="17")
    elif label == "two omitted":
        parser.add_argument("first", nargs="?", type=convert, default=m.SUPPRESS)
    elif label == "required then omitted":
        parser.add_argument("path")
        argv = ["log"]
    elif label in ("option then omitted", "intermixed"):
        parser.add_argument("--flag", action="store_true")
        argv = ["--flag"]
    elif label == "known args":
        argv = ["--extra"]
    elif label in ("explicit value", "invalid value"):
        argv = ["31" if label == "explicit value" else "bad"]
    elif label == "ordinary default":
        opts["default"] = "021"
    elif label == "invalid default":
        opts["default"] = "bad"
    elif label == "integer default":
        opts["default"] = 17
    elif label == "none default":
        opts["default"] = None
    elif label == "equal distinct string":
        opts["default"] = m.SUPPRESS.encode().decode()
    elif label == "provided sentinel text":
        argv = [m.SUPPRESS]
    elif label == "star":
        opts["nargs"] = "*"
    parser.add_argument(name, **opts)
    if label == "known args":
        ns, rest = parser.parse_known_args(argv)
        return vars(ns), rest, calls
    parse = parser.parse_intermixed_args if label == "intermixed" else parser.parse_args
    return vars(parse(argv, namespace)), calls


_CLOSURE = [
    "empty only", "two empty", "empty and borrowed", "empty classmethod",
    "empty staticmethod", "empty getter", "empty setter", "empty deleter",
    "wrapped empty", "extra free variable", "borrowed before empty",
    "empty then property", "empty then classmethod", "empty then staticmethod",
    "empty then super", "empty then wrapped", "empty then shared methods",
    "empty followed by frozen methods", "real before empty", "plain borrowed",
    "plain super", "none cell", "unrelated empty cell",
]


def _empty_method(variant):
    # Construct a function with an unbound free variable called __class__.
    __class__ = None
    _A = "constant"

    if variant == "extra free variable":
        def method(self):
            return _A, __class__
    elif variant == "unrelated empty cell":
        def method(self):
            return _A
        del _A
    else:
        def method(self, *args):
            return __class__

    if variant != "none cell":
        del __class__
    return method


def _wrapped(method):
    @wraps(method)
    def call(*args):
        return method(*args)
    return call


def _closure(m, label):
    class Source:
        def home(self):
            return __class__

    class Base:
        __slots__ = ()

        def home(self):
            return "base"

    gap = _empty_method(label)
    second = _empty_method("empty only")
    first = {
        "empty classmethod": classmethod(gap),
        "empty staticmethod": staticmethod(gap),
        "empty getter": property(gap),
        "empty setter": property(lambda self: 0, gap),
        "empty deleter": property(lambda self: 0, None, gap),
        "wrapped empty": _wrapped(gap),
    }.get(label, gap)

    class Child(Base):
        if label == "real before empty":
            def marker(self):
                return __class__

        if label == "borrowed before empty":
            prior = Source.home
        if label not in ("plain borrowed", "plain super"):
            early = first
        if label == "two empty":
            further = second
        if label != "empty only":
            borrowed = Source.home

        if label == "empty then property":
            @property
            def marker(self):
                return __class__
        elif label == "empty then classmethod":
            @classmethod
            def marker(cls):
                return __class__
        elif label == "empty then staticmethod":
            @staticmethod
            def marker():
                return __class__
        elif label in ("empty then super", "plain super"):
            def marker(self):
                return super().home()
        elif label == "empty then wrapped":
            @_wrapped
            def marker(self):
                return __class__
        elif label not in ("empty only", "empty and borrowed", "plain borrowed",
                            "real before empty", "empty followed by frozen methods"):
            def marker(self):
                return __class__

        if label == "empty then shared methods":
            def other(self):
                return __class__

    cls = m.dataclass(Child, slots=True, frozen=label == "empty followed by frozen methods")
    obj = cls()
    marker = getattr(obj, "marker", None)
    if label == "empty then property":
        local = marker is cls
    elif label in ("empty then super", "plain super"):
        local = marker()
    elif marker is not None:
        local = marker() is cls
    else:
        local = None

    var = "_A" if label == "unrelated empty cell" else "__class__"
    gap_cell = gap.__closure__[gap.__code__.co_freevars.index(var)]
    untouched = gap_cell.cell_contents is None if label == "none cell" else gap_cell == CellType()
    return (
        local,
        Source().home() is Source,
        obj.borrowed() is Source if hasattr(obj, "borrowed") else None,
        obj.other() is cls if hasattr(obj, "other") else None,
        untouched,
        second.__closure__[0] == CellType() if label == "two empty" else None,
    )


_SLOTS = [
    "no fields", "two fields", "default ignored", "factory ignored", "keyword only",
    "frozen", "weakref", "field doc", "existing base slot", "list initializer",
    "dict initializer", "explicit object init", "make dataclass", "python base init",
    "custom init", "custom annotated init", "generated inherited", "generated plain",
    "generated frozen", "generated keyword only", "generated annotation target",
    "generated default factory", "field init disabled", "ordinary class",
]


def _slots(m, label):
    class Base:
        __slots__ = ("units",)

    class Parent:
        __slots__ = ()

        def __init__(self, value: int):
            self.units = value + 1

    if label == "generated inherited":
        @m.dataclass(slots=True)
        class Parent:
            count: int

    base = {
        "existing base slot": Base, "list initializer": list, "dict initializer": dict,
        "python base init": Parent, "generated inherited": Parent,
    }.get(label, object)
    generate = label in (
        "generated plain", "generated frozen", "generated keyword only",
        "generated annotation target", "generated default factory", "field init disabled",
        "custom annotated init", "explicit object init",
    )

    if label == "make dataclass":
        cls = m.make_dataclass("Record", [("units", int)], slots=True, init=False)
    else:
        class Record(base):
            if label != "no fields":
                units: int
            if label in ("two fields", "existing base slot"):
                rate: float
            if label == "field doc":
                units = m.field(doc="quantity")
            elif label == "default ignored":
                units = 11
            elif label in ("factory ignored", "generated default factory"):
                units = m.field(default_factory=lambda: 13)
            elif label == "field init disabled":
                units = m.field(init=False, default=14)
            elif label == "custom init":
                def __init__(self, count):
                    self.units = count * 2
            elif label == "custom annotated init":
                def __init__(self, count: int) -> None:
                    self.units = count * 3
            elif label == "explicit object init":
                __init__ = object.__init__

        cls = m.dataclass(
            Record, slots=label != "ordinary class", init=generate,
            frozen=label in ("frozen", "generated frozen"),
            weakref_slot=label == "weakref",
            kw_only=label in ("keyword only", "generated keyword only"),
        )
    if label == "list initializer":
        obj = cls([1, 2])
    elif label == "dict initializer":
        obj = cls(a=1)
    elif label in ("generated plain", "generated frozen", "generated annotation target",
                   "custom init", "custom annotated init", "generated inherited",
                   "python base init"):
        obj = cls(6)
    elif label == "generated keyword only":
        obj = cls(units=8)
    else:
        obj = cls()

    if label == "generated annotation target":
        # The generated annotation function should read from the replacement class.
        cls.__annotations__ = {"units": float}
    init = cls.__init__
    annotate = getattr(init, "__annotate__", None)
    annotations = None
    if annotate is not None:
        annotations = tuple((k, getattr(v, "__name__", None)) for k, v in annotate(1).items())
    slots = getattr(cls, "__slots__", None)
    return (
        slots,
        tuple(f.name for f in m.fields(cls)),
        init is base.__init__,
        "__init__" in vars(cls),
        annotate is not None,
        annotations,
        getattr(obj, "units", None),
        obj.count if label == "generated inherited" else None,
        list(obj) if base is list else dict(obj) if base is dict else None,
        hasattr(obj, "__dict__"),
    )


_CASES = {
    "blank": _BLANK, "action": _ACTION, "align": _ALIGN,
    "suppress": _SUPPRESS, "closure": _CLOSURE, "slots": _SLOTS,
}
_PROBES = {
    "blank": _blank, "action": _action, "align": _align,
    "suppress": _suppress, "closure": _closure, "slots": _slots,
}


def cases(key):
    return list(_CASES[key])


def probe(key, m, param):
    return _PROBES[key](m, param)
