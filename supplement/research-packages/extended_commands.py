"""Additional Click observations, in fixed order, for reviewed sources only.

Run with CPython 3.15.3 -ESB beside commands.py and its two data files.
Each factory returns 24 delayed calls so a failure affects only its own row.
The private package loader executes the supplied source and is not a sandbox.
"""

from collections import UserList
from enum import IntEnum
from functools import partial

import commands


def _short_help(c):
    def snippet(text, limit=45, **options):
        return c.Command("index", help=text, **options).get_short_help_str(limit)

    def listing(width):
        # The command list computes its own limit from the longest command name.
        group = c.Group("book", commands=[
            c.Command("read", help="See ch. one for examples. More."),
            c.Command("rebuild", help="Update. Exit."),
        ])
        with c.Context(group, terminal_width=width) as ctx:
            formatter = ctx.make_formatter()
            group.format_commands(ctx, formatter)
            return formatter.getvalue()

    return (
        # Case of the following token, including text outside ASCII.
        partial(snippet, "Move from fig. three to app. four. More."),
        partial(snippet, "Call Dr. Sánchez today. More."),
        partial(snippet, "Open p. 25 first."),
        partial(snippet, "Use v1.2. next time. More."),
        partial(snippet, "Add réf. étrangère. Résumé."),
        partial(snippet, "См. главу первую. Далее."),
        partial(snippet, "Choose a.m.\u00a0or p.m.\tthen\nrepeat. Done."),
        partial(snippet, "Run e.g. 'echo' before exit."),
        partial(snippet, "Start now... then retry. Later."),
        # Paragraph boundaries and a no-wrap marker with or without a body.
        partial(snippet, "List etc.\n\nlowercase paragraph."),
        partial(snippet, "One ref. below\n\nnever include this."),
        partial(snippet, "\b\n  Size in oz. per serving. More."),
        partial(snippet, "\b\n\nsecond paragraph"),
        partial(snippet, "  \t\n\nOnly the second paragraph has text."),
        # Exact fit, one character short, a hyphen, and very small limits.
        partial(snippet, "See ex. one. More.", 12),
        partial(snippet, "See ex. one. More.", 11),
        partial(snippet, "See ex. one-two-three. End.", 16),
        partial(snippet, "Fit v. otherwise.", 6),
        partial(snippet, "Try vs. fail", 2),
        partial(snippet, "One-two-three-four", 8),
        # Overrides and deprecation labels are handled by Command itself.
        partial(snippet, "Auto vs. manual.", 6, short_help="  Manual v. automatic."),
        partial(snippet, "Print qty. ordered. Next.", deprecated="use count"),
        partial(listing, 54),
        partial(listing, 31),
    )


def _env_hint(c):
    def describe(envvar, *names, prefix=None, inherited=False, show=True,
                 auto=True, **options):
        # Formatting only. Even when a prefix is present, never resolve it.
        option = c.Option(names or ("--page-size",), envvar=envvar,
                          show_envvar=show, allow_from_autoenv=auto, **options)
        cmd = c.Command("print-all", params=[option])
        parent = None
        if inherited:
            parent = c.Context(c.Group("book"), auto_envvar_prefix=prefix)
            prefix = None
        with c.Context(cmd, info_name=cmd.name, parent=parent,
                       auto_envvar_prefix=prefix) as ctx:
            err = c.BadParameter("invalid", param=option, ctx=ctx)
            return (
                option.get_error_hint(None),
                err.format_message(),
                option.get_help_extra(ctx).get("envvars"),
                option.get_help_record(ctx),
            )

    return (
        # Preserve order, special characters, aliases and sequence boundaries.
        partial(describe, ["SOURCE PATH"], "-s", "--source-path"),
        partial(describe, ("A, B", "C D", "E"), prefix="book"),
        partial(describe, ["A'B", 'C"D', "D\\E"]),
        partial(describe, ("QUICK", "QUICK"), "--fast/--slow"),
        partial(describe, ["ÉDITION", "卷"], "/P", "/page"),
        partial(describe, UserList(["LOW", "HIGH"])),
        partial(describe, "PAGES, PER BOOK", "-p", "--pages"),
        partial(describe, " "),
        partial(describe, "READER'S_COPY", prefix="book"),
        partial(describe, ["", "FALLBACK"]),
        partial(describe, ["PUBLIC", "PRIVATE"], hidden=True),
        partial(describe, ("LOW", "HIGH"), show=False, required=True),
        # Empty declarations with other help metadata or inherited prefixes.
        partial(describe, [], required=True, help="Pages to print."),
        partial(describe, (), default=4, show_default=True),
        partial(describe, "", "--pages", "leaf_count", prefix="photo-tools"),
        partial(describe, [], prefix=""),
        partial(describe, (), prefix="my-book", inherited=True),
        partial(describe, "", prefix="book", auto=False, required=True),
        partial(describe, [], prefix="book", show=False),
        partial(describe, None, prefix="my-book", inherited=True),
        partial(describe, None, prefix="book", auto=False),
        partial(describe, ("OLD", "NEW"), prefix="book", auto=False),
        partial(describe, [], prefix="book", type=c.IntRange(1, 9),
                metavar="N", default=3, show_default=True),
        partial(describe, [], "--1", expose_value=False, prefix="book"),
    )


def _palette(c):
    class Index(IntEnum):
        BLACK = 0

    def nested():
        inner = c.style("core", fg=0, italic=True, reset=False)
        return c.style(inner + "!", bg=0, reverse=False)

    return (
        # Real styles, including simultaneous zeros and explicit style resets.
        partial(c.style, "sample", fg=0, bg=0, bold=False, dim=True),
        partial(c.style, 27, fg=0, bg="bright_black", reset=False),
        partial(c.style, "", fg=(255, 0, 255), bg=0, reset=False),
        nested,
        partial(c.style, "paper", fg=[0, 255, 1], bg="reset"),
        partial(c.style, "paper", fg="black", bg=255, blink=True, italic=False),
        partial(c.style, "paper", bg=Index.BLACK),
        partial(c.style, "paper", fg=None, bg=None, underline=True, reset=False),
        # Falsy and truthy invalid colors must be identified on either side.
        partial(c.style, "paper", fg=True),
        partial(c.style, "paper", fg=False, bg="red"),
        partial(c.style, "paper", fg="reset", bg=""),
        partial(c.style, "paper", bg="BLUE"),
        partial(c.style, "paper", bg=65535),
        partial(c.style, "paper", fg=-1),
        partial(c.style, "paper", bg=0.0),
        # RGB arity, channel types, channel bounds and unhashable values.
        partial(c.style, "paper", fg=[]),
        partial(c.style, "paper", bg=()),
        partial(c.style, "paper", bg=(1, 2, 3, 4)),
        partial(c.style, "paper", bg=[False, 0, 255]),
        partial(c.style, "paper", fg=(0, 1, -1)),
        partial(c.style, "paper", bg=[0, "5", 0]),
        partial(c.style, "paper", fg=(0.0, 2, 1)),
        partial(c.style, "paper", fg={"red": 5}),
        partial(c.style, "paper", fg=257, bg="also-invalid"),
    )


def _usage(c):
    def line(prog, width, prefix=None, args="", levels=0):
        formatter = c.HelpFormatter(width=width, indent_increment=4)
        for _ in range(levels):
            formatter.indent()
        formatter.write_usage(prog, args=args, prefix=prefix)
        return formatter.getvalue()

    def block(width):
        # A usage call should compose with adjacent writes and restored indents.
        formatter = c.HelpFormatter(width=width, indent_increment=3)
        formatter.write_heading("Examples")
        formatter.indent()
        formatter.write_usage("browse", prefix="$ ")
        formatter.write_usage("browse", "PATH", prefix="$ ")
        formatter.dedent()
        formatter.write_usage("quit")
        formatter.write_text("Done.")
        return formatter.getvalue()

    def command(width, *, nested=False, metavar=None, argument=False):
        params = [c.Argument(["volume"])] if argument else []
        cmd = c.Command("shelve", options_metavar=metavar, params=params,
                        add_help_option=False, help="Put a book away.")
        parent = c.Context(c.Group("book"), info_name="book") if nested else None
        with c.Context(cmd, info_name="shelve", parent=parent,
                       terminal_width=width) as ctx:
            return ctx.get_usage(), ctx.get_help()

    return (
        # 29 columns is the exact same-line threshold for "Run fold ".
        partial(line, "fold", 29, "Run "),
        partial(line, "fold", 28, "Run "),
        partial(line, "fold", 29, "Run ", "A B"),
        partial(line, "fold", 28, "Run ", "A B"),
        # Very narrow widths, long names, whitespace and ANSI sequences.
        partial(line, "make-index --all", 1),
        partial(line, "find an open shelf", 12, "→ "),
        partial(line, "排序", 50, "例 "),
        partial(line, "\x1b[32mprint\x1b[0m", 17, "call "),
        partial(line, "scan   ", 48, "try:"),
        partial(line, "scan\t", 15, ""),
        partial(line, "scan", 64, "   "),
        partial(line, "scan", 50, "", levels=2),
        partial(line, "x", 13, ">", levels=2),
        partial(line, "x", 55, levels=3),
        partial(line, "x", 55, "Run this command: ", levels=1),
        # Preserve wrapping and handling of nonempty argument strings.
        partial(line, "load", 47, "$ ", "SHELF [BOOKS]... [--replace-existing]", 1),
        partial(line, "load", 25, "", "A   B\tC D E F G", 1),
        partial(line, "load", 80, "try ", "   "),
        partial(block, 25),
        partial(block, 72),
        partial(command, 54),
        partial(command, 19, nested=True),
        partial(command, 54, metavar="[FLAGS]"),
        partial(command, 26, nested=True, argument=True),
    )


def _conversion(c):
    class DisplayOnly(ValueError):
        def __str__(self):
            return "translated diagnostic"

    class Silent(ValueError):
        def __str__(self):
            return ""

    class Binary(bytes):
        def __str__(self):
            raise UnicodeError("no display available")

    class Hidden(str):
        def __str__(self):
            raise RuntimeError("sensitive input cannot be displayed")

    def reject(value, error, *, context=False):
        def validate(_):
            raise error

        param = c.Option(["--code"], type=validate)
        if not context:
            return param.type(value)
        # With no parser to attach the metadata, the converter must pass it on.
        with c.Context(c.Command("check", params=[param])) as ctx:
            try:
                return param.type.convert(value, param, ctx)
            except c.BadParameter as exc:
                return exc.format_message(), exc.param is param, exc.ctx is ctx

    def hex_byte(text):
        number = int(text, 16)
        if number > 255:
            raise ValueError(f"byte too large ({number})")
        return number

    def parse(argv, *, argument=False, **options):
        # Exercise normal Click error augmentation with both argument kinds.
        if argument:
            param = c.Argument(["code"], type=hex_byte)
        else:
            options.setdefault("type", hex_byte)
            param = c.Option(["-c", "--code"], **options)
        command = c.Command("decode", params=[param])
        try:
            with command.make_context("decode", list(argv)) as ctx:
                return ctx.params["code"]
        except c.BadParameter as exc:
            return exc.format_message(), exc.param is param, exc.ctx.command_path

    return (
        # Check the rendered exception message, including false-valued args.
        partial(reject, "x1", DisplayOnly()),
        partial(reject, "x2", Silent("private detail")),
        partial(reject, "x3", ValueError(False), context=True),
        partial(reject, "x4", ValueError(None)),
        partial(reject, "x5", ValueError([])),
        partial(reject, "x6", ValueError(b"")),
        partial(reject, "x7", ValueError("  \t ")),
        partial(reject, "x8", ValueError(" untrimmed  誤り ")),
        partial(reject, "x9", ValueError("", "bad digit", 9)),
        partial(reject, b"\xff", UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad byte")),
        # Display of the input is only needed if the converter gave no message.
        partial(reject, Hidden("token"), ValueError("invalid token")),
        partial(reject, Binary(b"a\xffb"), Silent("ignored")),
        partial(reject, b"\xff", ValueError()),
        partial(reject, 0, ValueError("")),
        partial(reject, "", ValueError()),
        partial(reject, None, ValueError("not called")),
        partial(reject, "x", OverflowError("overflow")),
        partial(reject, "x", c.BadParameter("already formatted")),
        # Built-in diagnostics, explicit range checks and successful parses.
        partial(parse, ["-c", "zz"]),
        partial(parse, ["100"], argument=True),
        partial(parse, ["-c", "aa", "-c", "fff"], multiple=True),
        partial(parse, ["-c", "red", "100"], type=(str, hex_byte)),
        partial(parse, ["-c", "00", "-c", "ff"], multiple=True),
        partial(parse, ["ab"], argument=True),
    )


def _defaults(c):
    class Fields(c.ParamType):
        name = "field"
        envvar_list_splitter = "::"

    class Coordinates(c.ParamType):
        name = "coordinate"

        def split_envvar_value(self, value):
            # A type may override the entire operation, including normalisation.
            return tuple(part.strip().upper() for part in value.split("|"))

    def parse(value, *, argv=(), argument=False, nested=False, **options):
        if argument:
            param = c.Argument(["slot"], **options)
        else:
            param = c.Option(["-s", "--slot"], **options)
        command = c.Command("store", params=[param])
        defaults = {"slot": value}
        if nested:
            parent = c.Context(c.Group("book"), info_name="book",
                               default_map={"store": defaults})
            context_options = {"parent": parent}
        else:
            context_options = {"default_map": defaults}
        with command.make_context("store", list(argv), **context_options) as ctx:
            result = ctx.params["slot"], ctx.get_parameter_source("slot").name
            if nested:
                # Splitting a value for this parameter must leave the map intact.
                return result, ctx.lookup_default("slot")
            return result

    return (
        # Vary arity, heterogeneous tuple conversion and map lookup paths.
        partial(parse, "-1\u20032  3\n04", nargs=4, type=int),
        partial(parse, "0.1 -2e1", nargs=2, type=float, argument=True),
        partial(parse, "yes 2.5", type=(bool, float)),
        partial(parse, "part 03 b", type=(str, int, c.Choice(["a", "b"]))),
        partial(parse, "one two three", nargs=-1, argument=True),
        partial(parse, " \t ", nargs=-1, type=int, argument=True),
        partial(parse, lambda: "16 32", nargs=2, type=int),
        partial(parse, "11 off", type=(int, bool), nested=True),
        # Honor type-specific splitting, including empty fields and overrides.
        partial(parse, "::middle name::", nargs=3, type=Fields()),
        partial(parse, "north | west side", nargs=2, type=Coordinates()),
        partial(parse, "a | b | c", nargs=-1, type=Coordinates(), argument=True),
        # Incorrect arity and element validation must report the right fault.
        partial(parse, "a b c", nargs=2),
        partial(parse, "a b", type=(str, int, bool)),
        partial(parse, "1 11", nargs=2, type=c.IntRange(0, 10)),
        partial(parse, "1 bad", type=(int, bool)),
        partial(parse, " \n  ", nargs=2, type=Fields()),
        # Preserve scalar, structured, absent and explicit command-line input.
        partial(parse, " north | south ", type=Coordinates()),
        partial(parse, "leave  these spaces", argument=True),
        partial(parse, [("shelf a", "2"), ("shelf b", "5")],
                type=(str, int), multiple=True),
        partial(parse, ("front | back", "left | right"), nargs=2, type=Coordinates()),
        partial(parse, ["1", "2", "3"], argument=True, nargs=-1, type=int),
        partial(parse, None, nargs=2, default=(9, 9), type=int),
        partial(parse, "bad pair", argv=("-s", "book", "4"), type=(str, int)),
        partial(parse, "bad pair", argument=True, nargs=-1, type=int, argv=("4", "5")),
    )


_FACTORIES = {
    "c_short_help": _short_help,
    "c_env_hint": _env_hint,
    "c_palette": _palette,
    "c_usage": _usage,
    "c_conversion": _conversion,
    "c_defaults": _defaults,
}


def observe(key, source_text):
    """Return 24 output strings for trusted source. Let package load errors propagate."""
    path = commands.CASES[key]["file"]
    outputs = []
    with commands._CLICK_LOCK, commands._click(path, source_text) as click:
        cases = _FACTORIES[key](click)
        if len(cases) != 24:
            raise ValueError(f"Expected 24 examples for {key}")
        for case in cases:
            try:
                output = repr(case())
            except Exception as exc:
                output = f"{type(exc).__name__}: {exc}"
            outputs.append(output)
    return outputs
