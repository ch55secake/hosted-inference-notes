"""Recognise proposed diff bytes. No shell, filesystem, patching or evaluation."""

import re
from dataclasses import dataclass

HEAD = re.compile(r"diff --git a/([a-zA-Z0-9_+.@=/~-]{1,512}) b/\1")
INDEX = re.compile(r"index [0-9a-f]{4,64}\.\.[0-9a-f]{4,64}(?: 100(?:755|644))?")
HUNK = re.compile(
    r"@@ -(\d{1,9})(?:,(\d{1,9}))? \+(\d{1,9})(?:,(\d{1,9}))? @@(?: .*)?", re.ASCII
)
MARK = "\\ No newline at end of file"
BREAKS = (
    "diff ",
    "index ",
    "--- ",
    "+++ ",
    "@@ ",
    "rename ",
    "copy ",
    "new file mode ",
    "deleted file mode ",
    "Binary files ",
    "GIT binary patch",
    MARK,
)
VISIBLE = re.compile(r"\bgit diff(?:\s|$)")
CAP = 524288


@dataclass(frozen=True, slots=True)
class Section:
    path: str
    mode: str
    text: str


def take(rows, i):
    def current():
        return rows[i] if i < len(rows) else None

    m = HEAD.fullmatch(current() or "")
    if not m:
        return
    path = m[1]
    if any(x in ("", ".", "..") or x.lower() == ".git" for x in path.split("/")):
        return
    first = i
    i += 1
    mode = "edit"
    if current() in ("new file mode 100644", "new file mode 100755"):
        mode = "new"
        i += 1
    elif current() in ("deleted file mode 100644", "deleted file mode 100755"):
        mode = "delete"
        i += 1
    if not INDEX.fullmatch(current() or ""):
        return
    i += 1
    a = "/dev/null" if mode == "new" else "a/" + path
    b = "/dev/null" if mode == "delete" else "b/" + path
    if rows[i : i + 2] != ["--- " + a, "+++ " + b]:
        return
    i += 2
    count = delta = end = 0
    while (current() or "").startswith("@@ "):
        h = HUNK.fullmatch(current())
        if not h:
            return
        x, n, y, k = [int(z or "1") for z in h.groups()]
        if mode == "new" and (n or x or count):
            return
        if mode == "delete" and (k or y or count):
            return
        u = x + int(n == 0)
        v = y + int(k == 0)
        if u <= end or v < 1 or v != u + delta or not (n or k):
            return
        end = u + n - 1
        delta += k - n
        count += 1
        i += 1
        changed = False
        while n or k:
            line = current()
            if not line or line[0] not in " +-":
                return
            if line[0] != " ":
                changed = True
            n -= int(line[0] != "+")
            k -= int(line[0] != "-")
            if min(n, k) < 0:
                return
            i += 1
            if current() == MARK:
                i += 1
        if not changed:
            return
    if not count or i >= len(rows):
        return
    return Section(path, mode, "\n".join(rows[first:i]) + "\n"), i


def extract(text):
    """Return one contiguous group. Prefix and suffix may be other tool text."""
    if (
        not isinstance(text, str)
        or len(text) > CAP
        or "\x00" in text
        or len(text.encode()) > CAP
    ):
        return ()
    lines = text.split("\n")
    i = next(
        (n for n, z in enumerate(lines) if z.startswith("diff --git ")), len(lines)
    )
    if i == len(lines) or any(z.startswith(BREAKS) for z in lines[:i]):
        return ()
    result = []
    paths = set()
    while i < len(lines) and lines[i].startswith("diff --git "):
        q = take(lines, i)
        if q is None:
            return ()
        block, i = q
        if block.path in paths:
            return ()
        result.append(block)
        paths.add(block.path)
    if any(z.startswith(BREAKS) for z in lines[i:]):
        return ()
    return tuple(result)


def render(sections):
    return "".join(x.text for x in sections)


@dataclass(frozen=True, slots=True)
class Proposal:
    step: int
    single: str
    combined: str
    whole: bool
    sections: tuple[Section, ...]


def candidates(actions):
    """A stream function. It never sees the patch, task result or run length."""
    cache = {}
    total = 0
    for j, q in enumerate(actions, 1):
        if not (q.passed and q.full and q.matched and VISIBLE.search(q.command)):
            continue
        sections = extract(q.result)
        if not sections:
            continue
        for b in sections:
            old = cache.get(b.path)
            total += len(b.text.encode()) - (len(old.text.encode()) if old else 0)
            cache[b.path] = b
        raw = render(sections)
        # Each candidate is bounded. Larger cumulative proposals are withheld.
        merged = render(cache[p] for p in sorted(cache)) if total <= CAP else ""
        yield Proposal(j, raw, merged, raw == q.result, sections)


def unique(proposals, policy):
    used = set()
    for q in proposals:
        if policy == "whole" and not q.whole:
            continue
        text = q.combined if policy == "combined" else q.single
        if text and text not in used:
            used.add(text)
            yield q.step, text


def accept(candidate, submitted, same_contract):
    """Toy delivery condition for byte strings, never authorisation to run code."""
    return (
        same_contract is True
        and type(candidate) is bytes
        and type(submitted) is bytes
        and len(candidate) > 0
        and candidate == submitted
    )
