"""Parse only ordinary, same-path text diffs. Never write or apply a patch."""

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Block:
    path: str
    rows: tuple
    deleted: tuple
    start: int
    anchors: tuple = ()


@dataclass(frozen=True, slots=True)
class Target:
    blocks: tuple

    @property
    def paths(self):
        return frozenset(b.path for b in self.blocks)

    @property
    def strong(self):
        return all(
            len([x for x in b.rows if x.strip()]) >= 2
            and sum(len(x.strip()) for x in b.rows) >= 24
            for b in self.blocks
        )


HEADER = re.compile(r"diff --git a/([A-Za-z0-9_+./@=-]+) b/\1")
HUNK = re.compile(
    r"@@ -([0-9]{1,10})(?:,([0-9]{1,10}))? \+([0-9]{1,10})(?:,([0-9]{1,10}))? @@(?: .*)?"
)
INDEX = re.compile(r"index [a-f0-9]{4,64}\.\.[a-f0-9]{4,64}(?: 100(?:644|755))?")


def parse_diff(text):
    if not isinstance(text, str) or not text.strip():
        return "empty"
    if len(text) > 524288 or "\0" in text:
        return "large"
    rows = text.removesuffix("\n").split("\n")
    if any(
        x.startswith(
            (
                "new file mode ",
                "deleted file mode ",
                "rename from ",
                "rename to ",
                "copy from ",
                "copy to ",
                "Binary files ",
                "GIT binary patch",
            )
        )
        for x in rows
    ):
        return "structural"
    i = 0
    blocks = []
    seen = set()
    while i < len(rows):
        m = HEADER.fullmatch(rows[i])
        if not m:
            return "header"
        path = m.group(1)
        if (
            any(x in ("", ".", "..") for x in path.split("/"))
            or path in seen
            or len(path) > 512
        ):
            return "path"
        seen.add(path)
        i += 1
        if i < len(rows) and INDEX.fullmatch(rows[i]):
            i += 1
        if rows[i : i + 2] != ["--- a/" + path, "+++ b/" + path]:
            return "file"
        i += 2
        count = 0
        end = 0
        delta = 0
        while i < len(rows) and rows[i].startswith("@@ "):
            h = HUNK.fullmatch(rows[i])
            if not h:
                return "hunk"
            x, n, y, m = h.groups()
            x, n, y, m = int(x), int(n or "1"), int(y), int(m or "1")
            if x == 0 or n == 0:
                return "no_original"
            if y == 0 or m == 0:
                return "no_result"
            if y != x + delta or x <= end:
                return "order"
            end = x + n - 1
            delta += m - n
            i += 1
            src = []
            deleted = []
            dest = []
            changed = 0
            ops = []
            while i < len(rows) and rows[i].startswith((" ", "+", "-")):
                sign = rows[i][0]
                ops.append(sign)
                body = rows[i][1:].removesuffix("\r")
                i += 1
                if sign != "+":
                    src.append(body)
                if sign != "-":
                    dest.append(body)
                if sign == "-":
                    deleted.append(body)
                if sign != " ":
                    changed += 1
                if i < len(rows) and rows[i] == "\\ No newline at end of file":
                    i += 1
            if not changed or len(src) != n or len(dest) != m:
                return "counts"
            if not any(x.strip() for x in src):
                return "blank"
            if len(blocks) >= 128:
                return "cap"
            anchors = []
            cursor = 0
            for z in re.findall(r" +|[+-]+", "".join(ops)):
                if z.startswith(" "):
                    cursor += len(z)
                elif "-" in z:
                    cursor += z.count("-")
                else:
                    if cursor:
                        anchors.append(src[cursor - 1])
                    if cursor < len(src):
                        anchors.append(src[cursor])
            assert cursor == len(src)
            blocks.append(Block(path, tuple(src), tuple(deleted), x, tuple(anchors)))
            count += 1
        if not count:
            return "no_hunks"
    return Target(tuple(blocks))
