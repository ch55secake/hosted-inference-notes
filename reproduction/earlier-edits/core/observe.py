"""Portable engineering-session reduction for papers 82 and 85.

Read one ordered event stream per local JSONL file. A non-assistant event
breaks adjacency. A caller supplies location membership as an explicit boolean.
Commands are parsed as data. No database or project checkout is needed.
"""

import json
import re
import shlex
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "transfer")]

import lexical as lx
from broader import larger
from early import Argument, reduce
from schedule import Run, Step, Window, merge, tally

LOOKUP = {"read", "grep", "glob"}
TOOLS = LOOKUP | {"shell", "patch"}


def name(p):
    x = p.get("name")
    return x if x in TOOLS else "other"


def valid(p):
    return (p.get("state") or {}).get("status") == "completed"


def get_tools(parts):
    return [p for p in parts if p["type"] == "tool"]


def has_text(parts):
    return any(p["type"] == "text" and (p.get("text") or "").strip() for p in parts)


def tokens(m):
    t = m.get("tokens") or {}
    c = t.get("cache") or {}
    return {
        "fresh": t.get("input", 0),
        "cache_read": c.get("read", 0),
        "cache_write": c.get("write", 0),
        "visible": t.get("output", 0),
        "reason": t.get("reasoning", 0),
    }


VERBS = set(
    "test tests build check run-tests lint typecheck type-check fmt format verify validate ci all vet clippy nextest test-unit unit test:unit test:ci integration-test".split()
)
DIRECT = set(
    "pytest pyright mypy eslint stylelint xcodebuild gofmt shellcheck tap jest vitest mocha javac swiftformat biome cargo-test cargo-nextest".split()
)
FAMILY = set(
    "cargo go make gmake zig swift npm pnpm yarn bun deno cmake gradle gradlew ./gradlew mvn mvnw ./mvnw dotnet mix bazel sbt ruff nx turbo uv just task tox".split()
)
INSPECT = set("rg grep sed cat head tail wc ls find fd stat tree pwd which".split())
REVIEW = set(
    "status diff log branch show rev-parse worktree ls-tree remote blame grep ls-files".split()
)


def command(s):
    if (
        type(s) != str
        or not s
        or len(s) > 65536
        or any(
            i in s for i in ("\0", "\n", "\r", ";", "$(", chr(96), "<", ">", "|", "&")
        )
    ):
        return "unknown"
    try:
        a = shlex.split(s, posix=True)
    except ValueError:
        return "unknown"
    if not a:
        return "unknown"
    if a[0] == "env":
        a = a[1:]
        while a and re.match(r"^[A-Za-z_][A-Za-z_0-9]*=", a[0]):
            a = a[1:]
    if a[:1] == ["nova"]:
        a = a[1:]
        while a and a[0] in ("--compact", "--verbose", "--quiet"):
            a = a[1:]
        if a[:2] == ["run", "--"]:
            a = a[2:]
        if a[:1] == ["history"]:
            return "history"
    if a[:2] == ["nix", "develop"] and "-c" in a:
        a = a[a.index("-c") + 1 :]
    if a[:2] in (["uv", "run"], ["uvx", "run"], ["bun", "x"]):
        a = a[2:]
    if a[:1] == ["npx"]:
        a = a[1:]
    if not a:
        return "unknown"
    v, *args = a
    first = args[0] if args else ""
    if (
        v == "git"
        and first == "diff"
        and "--check" in args[: args.index("--") if "--" in args else len(args)]
    ):
        return "whitespace"
    if v == "git" and first in REVIEW:
        return "review"
    if v in INSPECT:
        return "observe"
    if v in DIRECT:
        return "check"
    if (
        re.fullmatch(r"python(?:3(?:\.[0-9]+)?)?", v)
        and first == "-m"
        and len(args) > 1
        and args[1]
        in ("pytest", "unittest", "compileall", "mypy", "py_compile", "ruff")
    ):
        return "check"
    if v == "cargo" and first.startswith("+"):
        args = args[1:]
    if v in ("npm", "pnpm", "yarn", "bun") and args and args[0] == "run":
        args = args[1:]
    if v in ("npm", "pnpm", "yarn", "bun") and args and args[0] in DIRECT:
        return "check"
    if v == "npm" and args[:1] == ["ci"]:
        return "unknown"
    if v in FAMILY and args and args[0] in VERBS:
        return "check"
    if v == "cmake" and first == "--build":
        return "check"
    if v == "tsc" and "--noEmit" in args:
        return "check"
    return "unknown"


def identify(p):
    typ = name(p)
    if typ != "shell":
        return typ
    if not valid(p):
        return "unknown"
    return command(((p["state"].get("input") or {}).get("command")))


TAGS = ("read", "grep", "glob", "patch", "shell", "other")


@dataclass(frozen=True, slots=True)
class Tool:
    tag: str
    ok: bool
    a: int | None
    b: int | None
    c: int | None

    def fits(self, ticks):
        t, f, s, e = ticks
        return (
            all(type(k) is int for k in (self.a, self.b, self.c))
            and t <= self.a <= self.b <= min(self.c, s)
            and self.c <= e
        )


def tool(item):
    info = item.get("time") or {}
    return Tool(
        item["name"] if item.get("name") in TAGS else "other",
        (item.get("state") or {}).get("status") == "completed",
        info.get("created"),
        info.get("ran"),
        info.get("completed"),
    )


def readclock(message):
    info = message.get("time") or {}
    v = tuple(info.get(k) for k in ("created", "firstToken", "streamed", "completed"))
    return (
        v if all(type(k) is int and k > 0 for k in v) and list(v) == sorted(v) else None
    )


def foreground(t, tag):
    st = t.get("state") or {}
    return (
        tag == "check"
        and valid(t)
        and type((st.get("metadata") or {}).get("exit")) is int
        and (st.get("input") or {}).get("background") in (None, False)
    )


def arg(ts, ticks):
    if len(ts) != 1 or name(ts[0]) != "patch":
        return None
    info = (ts[0].get("state") or {}).get("metadata") or {}
    files = info.get("files") or []
    paths = [f.get("file") for f in files]
    if not paths or not all(type(p) is str and p for p in paths):
        return None
    m = tool(ts[0])
    a = b = None
    if ticks and m.fits(ticks):
        a = m.a - ticks[0]
        b = m.b - ticks[0]
    changed = {f["file"] for f in files if f.get("status") == "modified"}
    return Argument(len(set(paths)), a, b, len(changed))


def classify(ts, labels):
    unknown = False
    blockers = set()
    for t, tag in zip(ts, labels, strict=True):
        if tag in ("read", "grep", "glob", "observe", "review"):
            continue
        if tag == "check":
            blockers.add("check")
            continue
        if name(t) != "shell":
            blockers.add("outside")
            continue
        q = lx.shell((((t.get("state") or {}).get("input") or {}).get("command")))
        if q.pure:
            continue
        blockers.update(q.labels & lx.BLOCK)
        unknown = True
    for k in (
        "outside",
        "check",
        "test_build",
        "mutation",
        "code",
        "agent",
        "other",
        "terminal",
    ):
        if k in blockers:
            return k
    return "unknown" if unknown else "source"


def observe(events):
    """Yield a decision, a broad classification and optional patch clock."""
    prev = False
    last = None
    for event in events:
        if event["kind"] != "assistant":
            prev = False
            last = None
            continue
        m = event["message"]
        p = event["parts"]
        if type(event["linked"]) is not bool:
            raise ValueError("location membership must be explicit")
        snap = (m.get("snapshot") or {}) if event["linked"] else {}
        start = snap.get("start")
        ts = get_tools(p)
        labels = tuple(map(identify, ts))
        ok = not m.get("error") and not m.get("retry") and all(map(valid, ts))
        ticks = readclock(m)
        duration = ticks[-1] - ticks[0] if ticks else 0
        fg = [foreground(t, tag) for t, tag in zip(ts, labels, strict=True)]
        v = None
        if any(fg) and ticks:
            tools = list(map(tool, ts))
            if all(x.ok and x.fits(ticks) for x in tools):
                t0 = ticks[0]
                runs = tuple(
                    Run(x.b - t0, x.c - t0, b) for x, b in zip(tools, fg, strict=True)
                )
                v = Window(ticks[2] - t0, duration, runs)
        z = tokens(m)
        step = Step(
            prev,
            ok,
            not has_text(p),
            tuple(map(name, ts)),
            labels,
            duration,
            z["visible"] + z["reason"],
            z["fresh"],
            bool(ticks),
            bool(start) and start == snap.get("end"),
            bool(start) and start == last,
            sum(fg),
            v,
        )
        yield step, classify(ts, labels), arg(ts, ticks)
        prev, last = True, snap.get("end")


def pool(sessions):
    """Input consists of (opaque project group, events) pairs."""
    reports = []
    wide = defaultdict(Counter)
    arguments = defaultdict(Counter)
    for project, items in sessions:
        records = list(observe(items))
        if not records:
            raise ValueError("each session must include an assistant event")
        rows, labels, meta = zip(*records, strict=True)
        reports.append((project, tally(rows)))
        for k, c in larger(rows, labels).items():
            wide[k].update(c)
        for k, c in reduce(rows, meta).items():
            arguments[k].update(c)
    if not reports:
        raise ValueError("no sessions supplied")
    return dict(field=merge(reports), broader=wide, input_clocks=arguments)


def stream(path):
    with path.open("rb") as f:
        for line in f:
            yield json.loads(line)


if __name__ == "__main__":
    if not (
        __debug__
        and sys.flags.isolated
        and sys.dont_write_bytecode
        and len(sys.argv) > 1
    ):
        sys.exit(
            "Usage: python3 -ISB core/observe.py group=file.jsonl [group=file.jsonl ...]"
        )
    try:
        files = [s.split("=", 1) for s in sys.argv[1:]]
        result = pool((group, stream(Path(path))) for group, path in files)
    except Exception:
        sys.exit(
            "Cannot reduce input. Check the local schema and group=file arguments."
        )
    print(json.dumps(result, sort_keys=True, indent=1))
