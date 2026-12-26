"""Six Click repair exercises. Evaluate reviewed Python sources only.

Run on CPython 3.15.3 with -ESB. The evaluator is not a sandbox.
The two data files must be beside this module. See commands.md.
"""
import functools
import gettext
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import sys
import typing
import zipfile
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

_HERE = Path(__file__)
_ZIP_SHA256 = "8931df8fb1b514df26a7452a94b3dd7785158145a7855ed278d7a874c197564a"
_META = json.loads(_HERE.with_suffix(".json").read_bytes())
CASES = {
    key: {"file": case["file"], "issue_text": case["issue_text"]}
    for key, case in _META["cases"].items()
}


@functools.cache
def _sources():
    blob = _HERE.with_suffix(".zip").read_bytes()
    if hashlib.sha256(blob).hexdigest() != _ZIP_SHA256 or _META["zip_sha256"] != _ZIP_SHA256:
        raise ValueError("Unexpected Click archive")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        return {
            name: archive.read(name).decode("utf-8")
            for name in archive.namelist() if name.endswith(".py")
        }


def source(key, good=False):
    """Return the full starting file or its byte-exact 8.5.1 repair."""
    case = _META["cases"][key]
    text = _sources()[case["file"]]
    if not good:
        lines = text.splitlines(keepends=True)
        for edit in reversed(case["reverse"]):
            lines[edit["first"] - 1:edit["last"]] = [edit["text"]]
        text = "".join(lines)
    digest = case["repaired_sha256" if good else "start_sha256"]
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != digest:
        raise ValueError(f"Unexpected source for {key}")
    return text


# Load the dependency graph into a fresh private namespace, including the
# release's public exports. This also wires imports such as core -> utils to
# the supplied source instead of a previously loaded copy of the target.
_CLICK_LOCK = RLock()
_ORDER = (
    "_compat", "_utils", "_textwrap", "globals", "utils", "exceptions", "types",
    "parser", "formatting", "termui", "core", "decorators", "__init__",
)


@functools.cache
def _trusted_code(path):
    return compile(_sources()[path], path, "exec", dont_inherit=True)


@contextmanager
def _click(target, text):
    # No sys.path changes or imports of a site-installed click. The private
    # name is unique to this session and never occurs in a probe result.
    loaded = {}
    root = "_exercise_click"
    translation = gettext.NullTranslations()
    try:
        for part in ("", *_ORDER[:-1]):
            name = f"{root}.{part}" if part else root
            if name in sys.modules:
                raise RuntimeError("Click exercise module collision")
            spec = importlib.machinery.ModuleSpec(name, loader=None, is_package=not part)
            mod = importlib.util.module_from_spec(spec)
            loaded[name] = sys.modules[name] = mod
            if part:
                setattr(loaded[root], part, mod)
        for part in _ORDER:
            path = f"click/{part}.py"
            mod = loaded[root] if part == "__init__" else getattr(loaded[root], part)
            mod.__file__ = path
            code = (compile(text, path, "exec", dont_inherit=True)
                    if path == target else _trusted_code(path))
            exec(code, vars(mod))
            # Bind only the aliases imported by Click. This keeps messages in
            # English and avoids looking for locale catalogs on the host.
            if vars(mod).get("_") is gettext.gettext:
                mod._ = translation.gettext
            if vars(mod).get("ngettext") is gettext.ngettext:
                mod.ngettext = translation.ngettext
        yield loaded[root]
    finally:
        for name, mod in loaded.items():
            if sys.modules.get(name) is mod:
                del sys.modules[name]
            # CPython retains functions decorated with @overload by module.
            # Release only the private names created above.
            registry = getattr(typing, "_overload_registry", None)
            if registry is not None:
                registry.pop(name, None)


def _short_help(c, i):
    help_text, limit = (
        ("Compare old vs. new labels. See details.", 45),
        ("Compare old labels. See details.", 45),
        ("Show e.g. missing rows. Then stop.", 45),
        ("Accept approx. four packets.", 45),
        ("Find i.e. words vs. phrases. Next.", 45),
        ("Check etc. 12 items.", 45),
        ("Review z.B. überlange Namen. Details.", 45),
        (" \b\n  Show\t e.g.\n totals.  Details.", 45),
        ("Count rows vs. columns\n\nSecond paragraph.", 45),
        ("Pick e.g. tiny high-priority tasks today.", 20),
        ("Only one paragraph", 3),
        ("Now vs. later.", 14),
    )[i]
    return c.Command("diff", help=help_text).get_short_help_str(limit)


def _env_hint(c, i):
    # No parsing, resolving or reading environment variables.
    envvar, show, prefix, auto, names = (
        (["APP_UNITS", "UNITS"], True, None, True, ["--units"]),
        ("UNITS", True, None, True, ["--units"]),
        (("DAYS",), True, None, True, ["-u", "--units"]),
        (["A B", "C,D", "E"], True, None, True, ["--units"]),
        ([], True, None, True, ["--units"]),
        ("", True, None, True, ["--units"]),
        ((), True, "APP", True, ["--units"]),
        ("", True, "APP", False, ["-u", "--units"]),
        (None, True, "APP", True, ["--units"]),
        (["LEFT", "RIGHT"], False, "IGNORED", True, ["--units"]),
        (("A", "A", "B"), True, "APP", True, ["--units"]),
        ("A,B", True, None, True, ["-u", "--units"]),
    )[i]
    opt = c.Option(names, envvar=envvar, show_envvar=show, allow_from_autoenv=auto)
    if i == 0:
        return opt.get_error_hint(None)
    ctx = c.Context(c.Command("measure", params=[opt]), auto_envvar_prefix=prefix)
    return opt.get_error_hint(ctx), opt.get_help_record(ctx)


def _palette(c, i):
    # style() constructs a string. No output goes to the terminal.
    opts = (
        {"fg": 0, "reset": False},
        {"fg": 1, "reset": False},
        {"bg": 0, "bold": True},
        {"fg": 255, "bg": (0, 17, 255)},
        {"fg": "bright_blue", "bg": "white", "underline": False},
        {"fg": "peach"},
        {"bg": -1},
        {"fg": 256},
        {"bg": False},
        {"fg": (1, 2)},
        {"bg": (0, 256, 2)},
        {"fg": (1, True, 3)},
    )[i]
    return c.style("ink", **opts)


def _usage(c, i):
    prog, args, prefix, width, indent = (
        ("report", "", None, 80, 0),
        ("report", "ITEM", None, 80, 0),
        ("report", "", None, 20, 0),
        ("report", "", None, 34, 0),
        ("report", "", None, 33, 0),
        ("check", "", "Run ", 60, 0),
        ("tools count", "", "", 55, 2),
        ("peek", "", "> ", 12, 3),
        ("résumé", "", "Mode ", 15, 0),
        ("tiny", "[OPTIONS] INPUT EXTRA", None, 24, 0),
        ("show", "ITEM [FILTER] LONGER-TEXT", "Call ", 31, 1),
        ("done", "", "\x1b[1mUse\x1b[0m ", 70, 0),
    )[i]
    f = c.HelpFormatter(width=width)
    for _ in range(indent):
        f.indent()
    if i == 0:
        f.write_usage(prog)
    else:
        f.write_usage(prog, args=args, prefix=prefix)
    return f.getvalue()


def _conversion(c, i):
    class RawPacket(bytes):
        def __str__(self):
            raise UnicodeError("packet has no text representation")

    def size(value):
        raise ValueError("expected a positive size")

    def packet(value):
        if value == "unused":
            raise ValueError
        if isinstance(value, bytes):
            raise ValueError("")
        if value == "old":
            raise ValueError("legacy\nformat")
        if value == "fifo":
            raise ValueError("débit inconnu")
        if value == "zero":
            raise ValueError(0)
        if value == "zone":
            raise ValueError("unsupported", "zone")
        if value == "broken":
            raise TypeError("configuration error")
        if value == "nested":
            raise c.BadParameter("already converted")
        if value == "small":
            return 1
        raise ValueError(f"unknown packet {value!r}")

    converter, value = (
        (size, "small"),
        (packet, "small"),
        (packet, "unused"),
        (packet, RawPacket(b"p\xff")),
        (packet, "old"),
        (packet, "fifo"),
        (packet, "zero"),
        (packet, "zone"),
        (packet, "broken"),
        (packet, "nested"),
        (packet, "large"),
        (packet, None),
    )[i]
    return c.Option(["--size"], type=converter).type(value)


def _defaults(c, i):
    class CommaItems(c.types.StringParamType):
        envvar_list_splitter = ","

    # No envvar declarations or automatic prefix. The last column supplies
    # parser input only, never a process invocation or command callback.
    spec, default, argv = (
        ({"nargs": 2, "type": int}, "12 34", []),
        ({"nargs": 2, "type": int}, [12, 34], []),
        ({"type": (str, int)}, "tile 17", []),
        ({"nargs": 3, "type": int}, " 1\t2\n  3 ", []),
        ({"nargs": 2, "type": CommaItems()}, "red chair,tea", []),
        ({"nargs": 1, "type": str}, "north east", []),
        ({"type": (str, int)}, ("town", 7), []),
        ({"nargs": 2, "type": int}, "2 3", ["--point", "8", "9"]),
        ({"nargs": 2}, "single", []),
        ({"nargs": 2, "type": int}, "1 two", []),
        ({"nargs": 2}, "", []),
        ({"nargs": 2}, None, []),
    )[i]
    opt = c.Option(["--point"], **spec)
    cmd = c.Command("plot", params=[opt])
    with cmd.make_context("plot", argv, default_map={"point": default}) as ctx:
        return ctx.params["point"]


_PROBES = {
    "c_short_help": _short_help,
    "c_env_hint": _env_hint,
    "c_palette": _palette,
    "c_usage": _usage,
    "c_conversion": _conversion,
    "c_defaults": _defaults,
}


def observe(key, source_text):
    """Observe twelve calls, reporting only traceback lines in the target."""
    path = CASES[key]["file"]
    probe = _PROBES[key]
    records = []
    with _CLICK_LOCK, _click(path, source_text) as click:
        for i in range(12):
            frames = []
            try:
                output = repr(probe(click, i))
            except Exception as exc:
                output = f"{type(exc).__name__}: {exc}"
                tb = exc.__traceback__
                while tb is not None:
                    if tb.tb_frame.f_code.co_filename == path:
                        frames.append(tb.tb_lineno)
                    tb = tb.tb_next
            records.append({"output": output, "frames": frames})
    return records
