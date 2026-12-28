"""Bounded, inert command-shape classifier. Never expands input or touches a filesystem."""

import re
from dataclasses import dataclass

LOOKUP = frozenset(("display", "listing", "search"))
BLOCK = frozenset(("code", "test_build", "agent", "mutation", "terminal", "other"))
HARD = frozenset(("code", "test_build", "agent", "mutation"))
INTERPRETER = re.compile(
    r"(python(?:[23](?:\.[0-9]+)?)?|pypy[23]?|node|perl|ruby|bash|sh|zsh|php|lua|deno|Rscript|julia)"
)
PATH = re.compile(r"[A-Za-z0-9_./+@,:=-]+")
WILD = re.compile(r"[A-Za-z0-9_./+@,:=*?-]+")
HEREMARK = re.compile(
    r"""<<-?[ \t]*(?:[A-Za-z_][A-Za-z0-9_]*|'[A-Za-z_][A-Za-z0-9_]*'|"[A-Za-z_][A-Za-z0-9_]*")(?=[ \t;&|<>\n]|$)"""
)
RANGES = re.compile(r"(?:[0-9]+|\$)(?:,(?:[0-9]+|\$))?p")
ESCAPED = frozenset(" \\|&;<>#'\"()[]?*")
NAV = frozenset(("cd",))
MUTATORS = frozenset(
    (
        "rm",
        "rmdir",
        "touch",
        "chmod",
        "chown",
        "truncate",
        "ln",
        "install",
        "mkdir",
        "cp",
        "mv",
        "patch",
        "apply_patch",
    )
)
BUILD = frozenset(
    (
        "make",
        "gmake",
        "ninja",
        "gcc",
        "g++",
        "clang",
        "clang++",
        "rustc",
        "javac",
        "pytest",
        "py.test",
        "nosetests",
        "jest",
        "vitest",
        "gradle",
        "mvn",
    )
)
OTHER = frozenset(
    (
        "sleep",
        "wait",
        "uname",
        "date",
        "whoami",
        "id",
        "nproc",
        "free",
        "ps",
        "df",
        "du",
        "which",
        "type",
        "hostname",
        "uptime",
        "lscpu",
        "nvidia-smi",
        "top",
        "htop",
        "pgrep",
        "curl",
        "wget",
        "ssh",
        "ping",
        "scp",
        "rsync",
    )
)
PACKAGE = {
    "go": {"run", "test", "build", "vet", "generate"},
    "cargo": {"test", "check", "run", "build", "clippy", "bench"},
    "npm": {"run", "start", "test", "exec"},
    "yarn": {"test", "build", "run", "start"},
    "pnpm": {"test", "run", "start"},
    "uv": {"run"},
    "bun": {"run", "test", "build"},
    "cmake": {"--build"},
    "dotnet": {"run", "test", "build"},
}
STATIC_SOURCE = frozenset(
    (
        "c cc cpp cxx h hh hpp hxx py pyi pyx rs go js jsx ts tsx mjs cjs java kt kts scala cs "
        "swift rb php sh bash zsh fish lua pl pm sql hs fs fsx m mm f f90 jl r zig dart ex exs erl "
        "clj ml mli asm s v sv cu css scss vue html"
    ).split()
)


@dataclass(frozen=True)
class Part:
    kind: str
    source: bool = False
    only_sources: bool = False
    wild: bool = False


@dataclass(frozen=True)
class Shape:
    labels: frozenset
    shell: bool = False
    source: bool = False
    only_sources: bool = False
    wild: bool = False
    helper: bool = False
    heredoc: bool = False
    clauses: int = 1

    @property
    def pure(self):
        return bool(self.labels) and self.labels <= LOOKUP


def one(tag, shell=False, source=False):
    return Shape(frozenset((tag,)), shell, source, source)


def operand(s, wild=True):
    return bool(s and not s.startswith("-") and (WILD if wild else PATH).fullmatch(s))


def is_source(s):
    final = s.rsplit("/", 1)[-1]
    return (
        operand(s, False)
        and "." in final
        and not final.startswith(".")
        and final.rsplit(".", 1)[1].lower() in STATIC_SOURCE
    )


def listing(kind, values):
    return Part(kind, wild=any("*" in w or "?" in w for w in values))


def display(files, piped):
    if files[:1] == ["--"]:
        files = files[1:]
    if not files:
        return Part("filter" if piped else "unknown")
    if not all(operand(x) for x in files):
        return Part("unknown")
    return Part(
        "display",
        any(map(is_source, files)),
        all(map(is_source, files)),
        any("*" in x or "?" in x for x in files),
    )


def search(rest, piped):
    long = {
        "--",
        "--files",
        "--hidden",
        "--no-heading",
        "--line-number",
        "--glob",
        "--no-ignore",
        "--files-with-matches",
        "--type",
        "--count",
        "--fixed-strings",
        "--no-messages",
        "--ignore-case",
        "--context",
        "--after-context",
        "--before-context",
        "--max-count",
        "--max-depth",
        "--smart-case",
        "--with-filename",
        "--no-filename",
        "--color=never",
        "--no-color",
        "--no-config",
        "--no-line-number",
    }
    seen = False
    skip = False
    others = []
    for x in rest:
        if skip:
            skip = False
            continue
        if x in {
            "--glob",
            "--type",
            "--context",
            "--after-context",
            "--before-context",
            "--max-count",
            "--max-depth",
            "-m",
            "-A",
            "-B",
            "-C",
            "-g",
            "-t",
        }:
            skip = True
            continue
        if (
            x.startswith("-")
            and x not in long
            and not re.fullmatch(r"-[iunNwFlrRvsHhAgeCBoSmctTzPxqEI0123456789]+", x)
        ):
            return Part("unknown")
        if x == "--files":
            seen = True
        if not x.startswith("-"):
            others.append(x)
    if skip or not (seen or others):
        return Part("unknown")
    if piped and len(others) <= 1 and not seen:
        return Part("filter")
    return listing("search", rest)


def classify(words, piped, here=False):
    if not words:
        return Part("unknown")
    name, *args = words
    if name.startswith(("/bin/", "/usr/bin/", "/usr/local/bin/")) and name.rsplit(
        "/", 1
    )[0] in ("/bin", "/usr/bin", "/usr/local/bin"):
        name = name.rsplit("/", 1)[-1]
    if name in MUTATORS or name == "tee" and any(operand(a) for a in args):
        return Part("mutation")
    if name == "sed" and args and (args[0].startswith("-i") or args[0] == "--in-place"):
        return Part("mutation")
    if name in ("codex", "claude", "opencode"):
        return Part("agent")
    if name in OTHER:
        return Part("other")
    if name in BUILD or name in PACKAGE and args and args[0] in PACKAGE[name]:
        return Part("test_build")
    if INTERPRETER.fullmatch(name):
        if args and args[0] in ("--version", "-V", "--help", "-h"):
            return Part("other")
        if args[:2] == ["-m", "pytest"] or args[:2] == ["-m", "unittest"]:
            return Part("test_build")
        if (
            here
            or piped
            or args
            and (args[0] in ("-", "-c", "-e", "-m", "-u", "--eval") or operand(args[0]))
        ):
            return Part("code")
        return Part("unknown")
    if here:
        return Part("unknown")
    if name == "cd" and not piped and len(args) == 1 and operand(args[0], False):
        return Part("navigate")
    if name == "echo" or name == "printf" and args and "%" not in args[0]:
        return Part("annotation")
    if name == "true" and not args:
        return Part("annotation")
    if name == "cat":
        while args and re.fullmatch("-[AbEnstTuv]+", args[0]):
            args = args[1:]
        return display(args, piped)
    if name in ("head", "tail"):
        if (
            len(args) > 1
            and args[0] in ("-n", "-c")
            and re.fullmatch(r"[+]?[0-9]+", args[1])
        ):
            args = args[2:]
        elif args and re.fullmatch(r"-(?:n|c)?\+?[0-9]+", args[0]):
            args = args[1:]
        return display(args, piped)
    if name == "nl":
        if args[:2] == ["-b", "a"]:
            args = args[2:]
        if args[:1] == ["-ba"]:
            args = args[1:]
        return display(args, piped)
    if name == "sed":
        if (
            len(args) >= 2
            and args[0] == "-n"
            and len(args[1]) <= 256
            and all(RANGES.fullmatch(x) for x in args[1].removesuffix(";").split(";"))
        ):
            return display(args[2:], piped)
        return Part("unknown")
    if name in ("grep", "rg", "fgrep", "egrep"):
        return search(args, piped)
    if name == "find":
        allow = {
            "-type",
            "-name",
            "-iname",
            "-maxdepth",
            "-mindepth",
            "-path",
            "-ipath",
            "-print",
            "-not",
            "-o",
            "-a",
            "-prune",
            "-L",
            "-P",
            "-size",
            "-mtime",
            "-depth",
            "-empty",
            "-print0",
        }
        if all(a in allow or operand(a) for a in args):
            return listing("search", args)
        return Part("unknown")
    if name == "pwd" and all(x in ("-P", "-L") for x in args):
        return Part("listing")
    if name in ("ls", "wc", "tree", "file", "stat", "dir"):
        switch = {
            "ls": r"-[a-zA-Z0-9]+",
            "dir": r"-[a-zA-Z0-9]+",
            "wc": r"-[lmcwL]+",
            "tree": r"-[dafilsprLt0123456789]+",
            "file": r"-[biL]+",
            "stat": r"-[Lt]+",
        }[name]
        paths = [x for x in args if operand(x)]
        if not all(x == "--" or re.fullmatch(switch, x) or operand(x) for x in args):
            return Part("unknown")
        if name == "wc" and not paths:
            return Part("filter" if piped else "unknown")
        if name in ("file", "stat") and not paths:
            return Part("unknown")
        return listing("listing", args)
    if piped:
        if name == "sort" and all(
            re.fullmatch(r"-[fnrughMVkbt0123456789]+", a) for a in args
        ):
            return Part("filter")
        if name == "uniq" and all(re.fullmatch(r"-[cdiu]+", x) for x in args):
            return Part("filter")
        if name == "cut" and all(
            re.fullmatch(r"-[bcfsd][-a-zA-Z0-9,:.]+", x) for x in args
        ):
            return Part("filter")
    return Part("unknown")


def shell(text, *, judge=classify, detail=None):
    if (
        not isinstance(text, str)
        or not text
        or len(text) > 131072
        or "\0" in text
        or "\r" in text
    ):
        return one("unknown", True)
    parts = []
    args = []
    word = []
    quote = ""
    started = piped = here = seen_here = pending = out = False
    cursor = 0
    need_redirect = False
    stream2 = False
    failed = False

    def emit():
        nonlocal started, need_redirect, out, failed
        if started:
            val = "".join(word)
            if need_redirect:
                if not operand(val, False):
                    failed = True
                elif val != "/dev/null":
                    out = True
                elif not stream2:
                    failed = True
                need_redirect = False
            else:
                args.append(val)
            started = False
            word.clear()

    def finish():
        nonlocal here, out
        if out:
            parts.append(Part("mutation"))
        part = judge(args, piped, here)
        if detail is not None:
            detail.append((tuple(args), part, piped, here))
        # A here-document is never a file lookup. For an obvious output redirect
        # or interpreter invocation the external action alone is classified.
        if (
            part.kind == "unknown"
            and out
            and args
            and args[0] in ("cat", "echo", "printf")
        ):
            part = None
        if part is not None:
            parts.append(part)
        args.clear()
        here = out = False

    while cursor < len(text) and not failed:
        if cursor > 16384 or len(args) > 256 or len(word) > 8192 or len(parts) > 64:
            failed = True
            break
        ch = text[cursor]
        if quote:
            if ch == quote:
                quote = ""
            elif ch == "\n" or (quote == '"' and ch in ("$", chr(96), "\\")):
                failed = True
            else:
                word.append(ch)
            cursor += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            started = True
            cursor += 1
            continue
        if ch == "\\":
            cursor += 1
            if cursor >= len(text):
                failed = True
            elif text[cursor] == "\n":
                cursor += 1
            elif text[cursor] in ESCAPED:
                word.append(text[cursor])
                started = True
                cursor += 1
            else:
                failed = True
            continue
        if ch in "$(`){!}~":
            failed = True
            break
        if ch == "#" and not started:
            end = text.find("\n", cursor)
            cursor = end if end >= 0 else len(text)
            continue
        if ch in " \t":
            emit()
            cursor += 1
            continue
        if ch == ">":
            if need_redirect or text.startswith(">(", cursor):
                failed = True
                break
            stream2 = started and "".join(word) == "2"
            if started and "".join(word) in ("1", "2"):
                started = False
                word.clear()
            emit()
            if text.startswith(">&", cursor):
                if (
                    not stream2
                    or text[cursor + 2 : cursor + 3] != "1"
                    or (cursor + 3 < len(text) and text[cursor + 3] not in " \t\n;|&")
                ):
                    failed = True
                    break
                cursor += 3
                continue
            need_redirect = True
            cursor += 2 if text.startswith(">>", cursor) else 1
            continue
        if ch == "<":
            emit()
            m = HEREMARK.match(text, cursor)
            if not m or need_redirect or seen_here:
                failed = True
                break
            here = seen_here = True
            cursor = m.end()
            continue
        if ch in "\n;|&":
            emit()
            if need_redirect or failed:
                failed = True
                break
            if ch == "\n" and seen_here:
                if args:
                    finish()
                cursor = len(text)
                pending = False
                break
            if ch == "\n" and not args:
                cursor += 1
                continue
            if not args or ch == "&" and not text.startswith("&&", cursor):
                failed = True
                break
            finish()
            sep = (
                text[cursor : cursor + 2]
                if text[cursor : cursor + 2] in ("&&", "||")
                else ch
            )
            cursor += len(sep)
            piped = sep == "|"
            pending = sep in ("&&", "||", "|")
            continue
        if ord(ch) < 32:
            failed = True
            break
        word.append(ch)
        started = True
        cursor += 1
    if not failed:
        emit()
    if failed or quote or need_redirect or pending and not args:
        parts.append(Part("unknown"))
    elif args:
        finish()
    if not parts:
        parts.append(Part("unknown"))
    extras = {"filter", "navigate", "annotation"}
    types = {p.kind for p in parts}
    labels = types - extras
    if not labels:
        labels = {"other"}
    if seen_here and not labels & BLOCK:
        labels.add("unknown")
    if any(
        p.kind == "navigate"
        and not any(q.kind in LOOKUP | BLOCK for q in parts[i + 1 :])
        for i, p in enumerate(parts)
    ):
        labels.add("unknown")
    return Shape(
        frozenset(labels),
        True,
        any(p.source for p in parts),
        labels == {"display"}
        and all(p.only_sources for p in parts if p.kind == "display"),
        any(p.wild for p in parts),
        bool(types & extras),
        seen_here,
        len(parts),
    )


def native(call, action, claude, txt):
    if isinstance(txt, str):
        return shell(txt)
    if action.name == "native_read":
        return one(
            "display",
            source=bool(action.displays and is_source(action.displays[0] or "")),
        )
    if action.name == "native_lookup":
        return one(
            "listing"
            if call.get("function_name") in ("list_dir", "list_files", "Glob")
            else "search"
        )
    if action.name in (
        "native_write",
        "native_edit",
        "native_patch_write",
        "native_patch_update",
    ):
        return one("mutation")
    if action.name == "delegation":
        return one("agent")
    if action.name == "terminal_input":
        return one("terminal", True)
    if action.name == "other_named":
        return one("other")
    return one("unknown", action.shell)
