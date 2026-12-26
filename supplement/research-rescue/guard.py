"""Pure preflight for an opt-in coding harness with a dedicated patch artifact.

These functions inspect *data*. They neither execute commands nor submit work.
Use only with a trusted, private, immutable snapshot and a preauthorized
declaration that the listed source paths express the agent's edit scope.
"""

import re

SUBMIT = "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt"
# Exact argument vector expressed in a small shell grammar. No shell expansion.
PATH = r"[A-Za-z0-9_@][A-Za-z0-9_./@+-]*"
CREATE = re.compile(
    rf"(?:cd /app && )?git diff -- (?P<paths>{PATH}(?: {PATH})*) > patch\.txt"
)
SOURCE = frozenset(
    [
        "c",
        "cc",
        "cpp",
        "cxx",
        "h",
        "hpp",
        "cs",
        "go",
        "java",
        "js",
        "jsx",
        "m",
        "mm",
        "php",
        "py",
        "rb",
        "rs",
        "scala",
        "swift",
        "ts",
        "tsx",
        "vue",
    ]
)
BLOCKED = re.compile(
    r"(^|[./_-])(?:tests?|testing|specs?|fixtures?|examples?|benchmarks?|"
    r"build|setup|conftest|generated|gen|vendor|node_modules|__tests__|"
    r"dist|migrations|scripts?|reproducer|reproduce|patch)(?=[./_-]|$)",
    re.IGNORECASE,
)
INDEX = re.compile(r"index [a-f0-9]{4,64}\.\.[a-f0-9]{4,64} 100(?:644|755)")
HUNK = re.compile(r"@@ -\d{1,10}(?:,(\d{1,10}))? \+\d{1,10}(?:,(\d{1,10}))? @@(?: .*)?")


def source_path(path):
    """Conservative path filter for this benchmark, not a content safety test."""
    return (
        len(path) <= 512
        and re.fullmatch(PATH, path) is not None
        and all(part and not part.startswith(".") for part in path.split("/"))
        and path.rsplit(".", 1)[-1] in SOURCE
        and "." in path.rsplit("/", 1)[-1]
        and BLOCKED.search(path) is None
    )


def declared(command):
    """Return the literal paths named in one successful isolated writer."""
    match = CREATE.fullmatch(command.strip(" \t\r\n"))
    if not match:
        return None
    files = match["paths"].split(" ")
    if not 1 <= len(files) <= 32 or len(set(files)) != len(files):
        return None
    if not all(source_path(path) for path in files):
        return None
    return frozenset(files)


def approved(manifest, snapshot):
    """Validate a complete snapshot of tracked edits against the declared scope.

    The trusted writer is git diff in an isolated checkout. This recognizer
    rejects new files, deletions, renames, mode changes and binary patches.
    Content-level correctness still requires the ordinary external verifier.
    """
    if (
        not manifest
        or not snapshot
        or len(snapshot.encode("utf-8")) > 2**20
        or not snapshot.endswith("\n")
        or "\0" in snapshot
        or "\r" in snapshot
    ):
        return False
    lines = snapshot[:-1].split("\n")
    seen = set()
    i = 0
    while i < len(lines):
        if i + 4 >= len(lines):
            return False
        head = re.fullmatch(rf"diff --git a/({PATH}) b/\1", lines[i])
        if not head or not INDEX.fullmatch(lines[i + 1]):
            return False
        p = head[1]
        if (
            p not in manifest
            or p in seen
            or not source_path(p)
            or lines[i + 2 : i + 4] != [f"--- a/{p}", f"+++ b/{p}"]
        ):
            return False
        seen.add(p)
        i += 4
        changed = False
        while i < len(lines) and (match := HUNK.fullmatch(lines[i])):
            old, new = (int(n) if n is not None else 1 for n in match.groups())
            i += 1
            if not old and not new:
                return False
            while old or new:
                if i == len(lines) or not lines[i] or lines[i][0] not in " +-":
                    return False
                mark = lines[i][0]
                changed |= mark in "+-"
                old -= mark != "+"
                new -= mark != "-"
                if old < 0 or new < 0:
                    return False
                i += 1
                if i < len(lines) and lines[i] == r"\ No newline at end of file":
                    i += 1
        if not changed:
            return False
    return seen == manifest


def display(manifest, raw):
    """Recover one complete visible diff from a successful inspection's stdout.

    The display may be surrounded by diagnostics. The caller still requires
    equality to the immutable artifact, so a clipped display cannot suffice.
    """
    if not raw or len(raw) > 2**21:
        return None
    lines = raw.split("\n")
    headers = [i for i, line in enumerate(lines) if line.startswith("diff --git a/")]
    hunks = [i for i, line in enumerate(lines) if HUNK.fullmatch(line)]
    if not headers or not hunks:
        return None
    start = next(
        (i for i in headers if i + 1 < len(lines) and INDEX.fullmatch(lines[i + 1])),
        None,
    )
    if start is None:
        return None
    last = hunks[-1]
    left, right = (
        int(n) if n is not None else 1 for n in HUNK.fullmatch(lines[last]).groups()
    )
    end = last + 1
    while left or right:
        if end == len(lines) or not lines[end] or lines[end][0] not in " +-":
            return None
        left -= lines[end][0] != "+"
        right -= lines[end][0] != "-"
        if left < 0 or right < 0:
            return None
        end += 1
        if end < len(lines) and lines[end] == r"\ No newline at end of file":
            end += 1
    if end >= len(lines):
        return None
    artifact = "\n".join(lines[start:end]) + "\n"
    return artifact if approved(manifest, artifact) else None


class TerminalMacro:
    """One-shot, opt-in decision logic independent of all archive metadata.

    'inspect' requests a separate local immutable read. 'compare' checks the
    current snapshot against an observed inspection. The caller must hold
    the same snapshot through dispatch, or fall back to the normal agent.
    No repository, test or transport side effects occur here.
    """

    def __init__(self, policy, *, delegated=False):
        if policy not in ("preview", "preflight"):
            raise ValueError(policy)
        self.policy = policy
        self.mode = "writer" if delegated else "done"
        self.paths = None
        self.candidate = None

    def observe(self, turn):
        if self.mode == "writer":
            if len(turn["cmds"]) != 1:
                return None
            act = turn["cmds"][0]
            if act.get("rc") != 0 or not (paths := declared(act["cmd"])):
                return None
            self.paths = paths
            if self.policy == "preflight":
                self.mode = "validate"
                return "inspect"
            self.mode = "inspection"
        elif self.mode == "inspection":
            self.mode = "done"
            if len(turn["cmds"]) != 1:
                return None
            act = turn["cmds"][0]
            if (
                act.get("rc") != 0
                or "patch.txt" not in act["cmd"]
                or "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in act["cmd"]
            ):
                return None
            self.candidate = display(self.paths, act.get("raw"))
            if self.candidate is not None:
                self.mode = "validate"
                return "compare"
        return None

    def finish(self, snapshot):
        if self.mode != "validate":
            return None
        self.mode = "done"
        if not approved(self.paths, snapshot):
            return None
        if self.policy == "preview" and self.candidate != snapshot:
            return None
        return SUBMIT
