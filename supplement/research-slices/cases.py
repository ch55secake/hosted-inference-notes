"""Behavioral oracles for trusted CPython modules. Only index zero is public.

Index one is a passing example for paired tracing. Indices two to seven
are additional checks deliberately absent from the diagnostic.
"""
import contextlib
import functools
import json
import sys
import types
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "fixes.json").read_text())
CASES = DATA["cases"]
COUNT = 8
MODULE = "example_library_under_test"
FILENAME = "target.py"


def source(key, repaired=False):
    case = CASES[key]
    with ZipFile(HERE / "cpython-source.zip") as archive:
        data = archive.read(case["file"])
    assert sha256(data).hexdigest() == DATA["files"][case["file"]]
    if repaired != (case["mode"] == "forward"):
        return data.decode()
    lines = data.decode().splitlines()
    for line, old, new in reversed(case["changes"]):
        i = line - 1
        assert lines[i:i + len(old)] == old
        lines[i:i + len(old)] = new
    return "\n".join(lines) + "\n"


def example(key, m, i):
    if key == "fill":
        return lambda: m.wrap(*[
            ("one two ABCDEFGHIJK", 8), ("one two ABCDEFGHIJK", 9),
            ("red demonstration", 4), ("z y xxxyyyzzz", 4),
            ("one two three", 7), ("abcde abcdef", 5),
            ("x abcdef", 2), ("abc", 1)
        ][i], **[{}, {}, {}, {"max_lines": 5}, {}, {}, {"drop_whitespace": False},
                 {"break_long_words": False}][i])
    if key == "width":
        n, width, expand = [(17, 30, True), (17, 80, True), (12, 25, True),
                            (8, 26, True), (17, 30, False), (16, 32, True),
                            (18, 28, True), (4, 21, True)][i]
        value = {"x": 11, "y": 22} if i < 5 else [17, 18, 19]
        obj = {"k" * n: value}
        return lambda: m.pformat(obj, width=width, expand=expand)
    if key == "tiny":
        x, y = [(2e-200, 2e-124), (2., 8.), (1e-155, 2e-155),
                (8e-167, 1e-156), (1e-260, 0.), (1e-270, 3e-276),
                (1.5e300, 2e200), (1.75e-154, 9.25e-152)][i]
        return lambda: m._sqrtprod(x, y)
    if key == "mean":
        seq = [[1, -12, 4], [1, 2, 4], [-0.25, 2], [0, -17], [4, 9],
               [-33.75], [0, 1], []][i]
        return lambda: m.geometric_mean(seq)
    if key == "power":
        class Reflect:
            def __rpow__(self, base):
                return (type(base).__name__, str(base))

        a = m.Fraction([5, 5, -4, 7, 1, 9, 5, 11][i], [3, 3, 7, 9, 4, 4, 3, 4][i])
        b = [Reflect(), 2, Reflect(), -2, m.Fraction(1, 2), 0.5, 1j, object()][i]
        return lambda: a ** b
    if key == "delimiter":
        sep, line, novalue = [
            ((" ", "="), "port local=80", False), (("=",), "port local=80", False),
            ((" ", "="), "data    key=world", True),
            ((" ", "="), "foo bar baz", False), ((" ",), "a b c d", True),
            (("\t", ":"), "some\tfield:value", False), ((":",), "display name: x", True),
            (("=", ":"), "display name = 23", False)
        ][i]
        def parse():
            p = m.ConfigParser(delimiters=sep, allow_no_value=novalue)
            p.read_string("[x]\n" + line + "\n")
            return list(p.items("x"))
        return parse
    if key == "blank":
        rows = ["key", "key = here", "key = None", "key = ",
                "key", "key", "key", "key = a"]
        expands = ["${key}", "${key}", "${key}", "<${key}>",
                   "<${key}>", "${key}${key}!", "${box:key}", "${key}-$${key}"]
        p = m.ConfigParser(interpolation=m.ExtendedInterpolation(), allow_no_value=True)
        p.read_string("[box]\n" + rows[i] + "\nout=" + expands[i] + "\n")
        return lambda: p["box"]["out"]
    if key == "action":
        p = m.ArgumentParser(prog="prog", add_help=False, color=False)
        action = ["missing", "store", "bad name", 1337, "append", "store_true",
                  "InvalidAction", "count"][i]
        return lambda: type(p.add_argument("--foo", action=action)).__name__
    if key == "align":
        import _colorize
        f = m.HelpFormatter("demo", width=76)
        p = m.ArgumentParser(prog="demo", add_help=False, color=False)
        args = [("-r",), ("-r",), ("--open",), ("-m", "--more"),
                ("foo",), ("-i",), ("foo",), ("--long-name",)][i]
        action = p.add_argument(*args, help="words", action="store" if i in (3,4,6,7) else "store_true")
        if i not in (1, 6):
            f._cached_theme = _colorize.get_theme(force_color=True).argparse
            f._cached_decolor = _colorize.decolor
        def display():
            f.add_argument(action)
            return _colorize.decolor(f.format_help())
        return display
    if key == "suppress":
        p = m.ArgumentParser(prog="demo", add_help=False, color=False, exit_on_error=False)
        default = [m.SUPPRESS, "7", m.SUPPRESS, m.SUPPRESS, "21",
                   m.SUPPRESS, m.SUPPRESS, ""][i]
        args = [[], [], ["99"], [], [], [], [], []][i]
        kind = [int, int, int, float, float, str, int, str][i]
        if i in (5, 6):
            p.add_argument("--n", type=kind, nargs="?", default=default)
        else:
            p.add_argument("n", nargs="?", default=default, type=kind)
        return lambda: vars(p.parse_args(args))
    if key == "closure":
        def make_empty():
            if False:
                __class__ = None
            def inspect_class(self):
                return __class__
            return inspect_class
        class Owner:
            def inspect_class(self):
                return __class__
        class C:
            x: int
            def inspect_class(self):
                return __class__
        if i in (0, 3, 4, 6):
            save = C.inspect_class
            del C.inspect_class
            method = make_empty()
            C.f = [method, staticmethod(method), classmethod(method), property(method)][(0, 3, 4, 6).index(i)]
            C.inspect_class = save
        if i == 2:
            C.other = Owner.inspect_class
        if i == 5:
            C.f = lambda self: 2
        def decorate():
            cls = m.dataclass(slots=True, frozen=i == 7)(C)
            return (cls(4).inspect_class() is cls, getattr(cls, "other", lambda _: Owner)(None) is Owner)
        return decorate
    if key == "slots":
        class Item:
            units: int
        if i in (2, 3):
            Item.__init__ = lambda self: None
        if i == 4:
            Item.units = 4
        def decorate():
            out = m.dataclass(slots=i != 6, init=i in (1, 3, 4, 7),
                              frozen=i in (5, 7))(Item)
            return (out.__dict__.get("__slots__"), out.__init__ is object.__init__,
                    getattr(out.__init__, "__annotate__", None) is not None)
        return decorate
    if key == "flags":
        class Mode(m.IntFlag if i in (3, 4, 6) else m.Flag):
            OPEN = 1
            WRITE = 2
            CHECK = 4
        Mode.__module__ = "app.options"
        mode = Mode([1, 0, 3, 2, 6, 4, 9, 7][i])
        return lambda: m.global_flag_repr(mode)
    if key == "wrapped":
        def wrap(fn):
            @functools.wraps(fn)
            def wrapper(*args, **kw):
                return fn(*args, **kw)
            return wrapper
        def custom_init(self, seed, count=2): pass
        def custom_new(cls, name, *, flag=False): pass
        class C: pass
        if i in (0, 1, 2, 3, 7):
            C.__init__ = [wrap(staticmethod(custom_init)), custom_init, wrap(classmethod(custom_init)),
                          wrap(custom_init), None, None, None, wrap(object.__init__)][i]
        if i == 6:
            C.__init__ = wrap(staticmethod(lambda x, *, alpha=1: None))
        if i in (4, 5):
            C.__new__ = staticmethod(wrap(custom_new if i == 4 else object.__new__))
        return lambda: str(m.signature(C, follow_wrapped=i != 3))
    if key == "equality":
        class Call:
            def __call__(self, arg, /, extra=42):
                pass
            if i in (0, 2, 4):
                def __eq__(self, rhs):
                    if i == 0:
                        raise RuntimeError("not comparable")
                    return i == 2
        obj = [Call(), Call(), Call(), type, Call(), object, len, Call][i]
        return lambda: str(m.signature(obj))
    if key == "binding":
        def required(a, /, **rest): pass
        def optional(a=3, /, **rest): pass
        def pair(x, y, /, **more): pass
        fn = [required, optional, required, pair, optional, required, pair, required][i]
        sig = m.signature(fn)
        args = [(), (), (2,), (1,), (1,), (), (4, 5), ()][i]
        kw = [{"a": 2}, {"a": 2}, {"a": 5}, {"y": 7}, {"a": 6}, {},
              {"z": 4}, {"a": 9}][i]
        return lambda: dict((sig.bind_partial if i == 7 else sig.bind)(*args, **kw).arguments)
    if key == "type":
        def f(x): return x
        def w(x): return x
        w.__wrapped__ = f
        class Box:
            __wrapped__ = w
        obj = [classmethod, w, staticmethod, Box, f, w, w, Box][i]
        if i == 6:
            w.__wrapped__ = Box
        def unwrap():
            result = m.unwrap(obj, stop=(lambda _: True) if i == 5 else None)
            return result.__name__ if hasattr(result, "__name__") else type(result).__name__
        return unwrap
    if key == "dispatch":
        class Router:
            @m.singledispatchmethod
            def lookup(self, item): return "default"
            @lookup.register(int)
            def by_number(self, item): return "int"
            @lookup.register(float)
            @classmethod
            def by_float(cls, item): return "float"
            @lookup.register(str)
            @staticmethod
            def by_text(item): return "str"
        obj = Router()
        arg = [9, 9, 2., "s", (), 2., "s", 1j][i]
        if i in (0, 2, 3, 4):
            return lambda: Router.lookup(obj, arg)
        return lambda: obj.lookup(arg)
    raise AssertionError(key)


def load(source_text):
    lib = types.ModuleType(MODULE)
    lib.__file__ = FILENAME
    sys.modules[MODULE] = lib
    exec(compile(source_text, FILENAME, "exec", dont_inherit=True), lib.__dict__)
    return lib


def observe(key, text, i, recorder=None):
    lib = load(text)
    run = example(key, lib, i)
    try:
        with recorder if recorder is not None else contextlib.nullcontext():
            value = run()
    except Exception as exc:
        tb = exc.__traceback__
        lines = []
        while tb is not None:
            if tb.tb_frame.f_code.co_filename == FILENAME:
                lines.append(tb.tb_lineno)
            tb = tb.tb_next
        return f"{type(exc).__name__}: {exc}", lines
    return repr(value), []


if __name__ == "__main__":
    for key in CASES:
        for i in range(COUNT):
            faulty, checked = [observe(key, source(key, mode), i)[0] for mode in (False, True)]
            if i == 0:
                print(key, repr(faulty[:68]), "=>", repr(checked[:68]), end=" ")
            print("x" if faulty != checked else ".", end="")
        print()
