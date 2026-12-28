"""Conservative syntax labels. Never evaluate, expand, interpolate, import or run any input."""

import posixpath
import re
from dataclasses import dataclass

CODE = frozenset(
    (
        "c cc cpp cxx h hh hpp hxx py pyi pyx rs go js jsx ts tsx mjs cjs java kt kts scala cs "
        "swift rb php sh bash zsh fish lua pl pm sql hs fs fsx m mm f f90 jl r zig dart ex exs erl "
        "clj ml mli asm s v sv cu css scss vue html"
    ).split()
)
EXEC = {"exec_command", "shell_command", "shell"}
READ = {"read_file", "Read", "read"}
SEARCH = {"grep_files", "list_dir", "search", "list_files", "Glob", "Grep"}
EDIT = {"edit_file", "Edit", "MultiEdit", "replace_file_content"}
WRITE = {"write_file", "Write"}
PATCH = {"apply_patch"}
DELEGATE = {"spawn_agent", "Agent", "Task", "delegate"}
PATH = re.compile(r"[A-Za-z0-9_./+@-]+")
DISPLAY = {"head", "tail", "cat", "nl", "sed"}
SIMPLE_LIST = {"pwd", "ls", "tree", "wc", "stat", "file"}
CONNECT = {"&&", "||", "|", ";"}


def path_key(raw, cwd):
    if (
        not isinstance(raw, str)
        or not PATH.fullmatch(raw)
        or raw.startswith("-")
        or ".." in raw.split("/")
    ):
        return None
    if raw.startswith("/"):
        return posixpath.normpath(raw)
    if cwd:
        if (
            not isinstance(cwd, str)
            or not PATH.fullmatch(cwd)
            or ".." in cwd.split("/")
        ):
            return None
        raw = posixpath.join(cwd, raw)
    return posixpath.normpath(raw)


def is_source(path):
    return bool(path and posixpath.splitext(path)[1].lstrip(".").lower() in CODE)


def atoms(text):
    """Return literal arguments and unquoted separators, rejecting unsupported shell features."""
    if not text.strip() or len(text) > 16384:
        return None
    quote = None
    word = ""
    present = False
    commands = []
    args = []
    sep = ""
    i = 0
    while i < len(text):
        c = text[i]
        if c in "\r\n\x00":
            return None
        if quote:
            if c == quote:
                quote = None
            elif quote == '"' and c in "\\$" + chr(96):
                return None
            else:
                word += c
        elif c in ("'", '"'):
            quote = c
            present = True
        elif c in " \t;&|":
            if present:
                args.append(word)
                word = ""
                present = False
            if c not in " \t":
                if not args:
                    return None
                commands.append((sep, args))
                args = []
                sep = c
                if text[i : i + 2] in ("&&", "||"):
                    sep = text[i : i + 2]
                    i += 1
                if sep not in CONNECT:
                    return None
        elif c in "\\$#~<>()*?[]{}!%" + chr(96):
            return None
        else:
            word += c
            present = True
        i += 1
    if quote:
        return None
    if present:
        args.append(word)
    if args:
        commands.append((sep, args))
    elif sep != ";":
        return None
    return commands or None


def display_paths(args, cwd, piped):
    cmd, rest = args[0], args[1:]
    if cmd == "cat":
        while rest and re.fullmatch("-[AbEnstTuv]+", rest[0]):
            rest = rest[1:]
    elif cmd in {"head", "tail"}:
        if (
            len(rest) >= 2
            and rest[0] in {"-n", "-c"}
            and re.fullmatch(r"[+]?\d+", rest[1])
        ):
            rest = rest[2:]
        elif rest and re.fullmatch(r"-(?:n|c)?\+?\d+", rest[0]):
            rest = rest[1:]
    elif cmd == "nl":
        if rest[:2] == ["-b", "a"]:
            rest = rest[2:]
        elif rest[:1] == ["-ba"]:
            rest = rest[1:]
    elif cmd == "sed":
        if (
            len(rest) < 2
            or rest[0] != "-n"
            or not re.fullmatch(r"\d+(?:,(?:\d+|\$))?p", rest[1])
        ):
            return None
        rest = rest[2:]
    else:
        return None
    if rest[:1] == ["--"]:
        rest = rest[1:]
    if not rest and not piped:
        return None
    names = [path_key(p, cwd) for p in rest]
    return names if all(names) else None


def discovery(a):
    verb, params = a[0], a[1:]
    if verb in SIMPLE_LIST:
        if verb == "tree" and any(
            x.startswith("-") and not re.fullmatch(r"-[adfilLprst0123456789]+", x)
            for x in params
        ):
            return False
        if verb == "file" and any(x.startswith("-") for x in params):
            return False
        return all(
            PATH.fullmatch(x)
            and (not x.startswith("-") or re.fullmatch(r"-[a-zA-Z0-9]+", x))
            for x in params
        )
    if verb in {"rg", "grep"}:
        # Reject non-allowlisted switches, including external preprocessors.
        return bool(params) and all(
            not x.startswith("-")
            or re.fullmatch(r"-[iunNwFlrRvsHhAgeCBo0123456789]+", x)
            or x
            in {
                "--",
                "--files",
                "--hidden",
                "--no-heading",
                "--line-number",
                "--glob",
                "--no-ignore",
                "--files-with-matches",
                "--type",
            }
            for x in params
        )
    if verb == "find":
        return all(
            not x.startswith("-")
            or x
            in {
                "-type",
                "-name",
                "-iname",
                "-maxdepth",
                "-mindepth",
                "-path",
                "-print",
                "-not",
                "-o",
                "-a",
                "-prune",
            }
            for x in params
        )
    return False


@dataclass(frozen=True)
class Action:
    name: str
    shell: bool = False
    displays: tuple = ()
    edits: tuple = ()
    lookup: bool = False
    opaque: bool = False
    marker: bool = False

    @property
    def native_read(self):
        return self.name == "native_read"

    @property
    def native_lookup(self):
        return self.name in {"native_read", "native_lookup"}

    @property
    def direct(self):
        return self.name in {"native_read", "direct"}

    @property
    def direct_source(self):
        return (
            self.direct
            and bool(self.displays)
            and all(is_source(p) for p in self.displays)
        )

    @property
    def update(self):
        return self.name in {
            "native_edit",
            "literal_patch_update",
            "native_patch_update",
        }

    @property
    def mutation(self):
        return self.update or self.name in {
            "literal_patch_write",
            "native_patch_write",
            "literal_output",
            "native_write",
        }


def patch(text, cwd, shell):
    if not isinstance(text, str):
        return None
    rows = text.strip().split("\n")
    if shell:
        if len(rows) < 5:
            return None
        opening = re.fullmatch(
            r"\s*apply_patch\s*<<\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1\s*", rows[0]
        )
        if not opening or rows[-1] != opening[2] or opening[2] in rows[1:-1]:
            return None
        rows = rows[1:-1]
    if not rows or rows[0] != "*** Begin Patch" or rows[-1] != "*** End Patch":
        return None
    headers = [
        m
        for line in rows
        if (m := re.fullmatch(r"\*\*\* (Update|Add|Delete) File: (.+)", line))
    ]
    if not headers:
        return None
    updates = [h for h in headers if h[1] == "Update"]
    edits = tuple(path_key(h[2], cwd) for h in updates)
    tag = ("literal_patch" if shell else "native_patch") + (
        "_update" if updates else "_write"
    )
    return Action(tag, shell=shell, edits=edits, marker=True)


def shell_action(text, cwd):
    if not isinstance(text, str):
        return Action("opaque_shell", shell=True, opaque=True)
    marker = "*** Begin Patch" in text
    p = patch(text, cwd, True) if marker else None
    if p:
        return p
    if not marker:
        # Literal output redirection is only a write attempt, never an existing-file update label.
        out = re.match(
            r"^\s*cat\s*>>?\s*([A-Za-z0-9_./+@-]+)\s*<<\s*(['\"]?)([A-Za-z_]\w*)\2\s*\n",
            text,
        )
        if out and path_key(out[1], cwd) and text.rstrip().endswith("\n" + out[3]):
            return Action("literal_output", shell=True)
    parts = atoms(text)
    if not parts:
        return Action("opaque_shell", shell=True, opaque=True, marker=marker)
    names = []
    lookup = unsupported = False
    for sep, args in parts:
        if args[0] in DISPLAY:
            files = display_paths(args, cwd, sep == "|")
            if files is not None:
                names.extend(files)
                continue
        if discovery(args):
            lookup = True
        else:
            unsupported = True
    name = (
        "opaque_shell"
        if unsupported
        else "direct"
        if names and not lookup
        else "lookup"
    )
    return Action(
        name,
        shell=True,
        displays=tuple(names),
        lookup=lookup,
        opaque=unsupported,
        marker=marker,
    )


def classify(tool):
    name = tool.get("function_name")
    args = tool.get("arguments")
    if not isinstance(args, dict):
        return Action("opaque_tool", opaque=True)
    cwd = args.get("workdir")
    p = path_key(args.get("file_path", args.get("path")), cwd)
    if name in EXEC:
        if args.get("shell"):
            return Action("opaque_shell", shell=True, opaque=True)
        return shell_action(args.get("cmd", args.get("command")), cwd)
    if name == "write_stdin":
        return Action("terminal_input", shell=True, opaque=True)
    if name in READ:
        return Action("native_read", displays=(p,))
    if name in SEARCH:
        return Action("native_lookup", lookup=True)
    if name in EDIT:
        return Action("native_edit", edits=(p,))
    if name in WRITE:
        return Action("native_write")
    if name in PATCH:
        return patch(args.get("input", args.get("patch")), cwd, False) or Action(
            "native_write"
        )
    if name in DELEGATE:
        return Action("delegation")
    if name in {"view_image", "update_plan", "request_user_input"}:
        return Action("other_named")
    return Action("opaque_tool", opaque=True)
