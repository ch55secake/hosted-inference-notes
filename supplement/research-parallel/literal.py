"""Elide a leading literal cat via Bash printf, leaving the continuation intact.

This module parses inert text. It never executes a script or accesses a file.
Use only under the command-environment assumptions in protocol.md.
"""

import re
from dataclasses import dataclass

# Quoted static markers, simple path components and exactly two redirects.
# Do not match a pipe, a conditional, an unquoted delimiter or a second writer.
NAME = r"(?:/[a-zA-Z0-9_.@+-]+|[a-zA-Z0-9_.@+-]+)(?:/[a-zA-Z0-9_.@+-]+)*"
DEST = rf"""(?P<op>>>?)[ \t]*(?P<pq>['"]?)(?P<target>{NAME})(?P=pq)"""
DOC = r"""<<[ \t]*(?P<q>['"])(?P<tag>[A-Za-z_][A-Za-z_0-9]{0,63})(?P=q)"""
START = (
    rf"\A(?P<lead>[ \t]*(?:cd[ \t]+(?P<dir>{NAME})[ \t]*(?P<sep>&&|;)[ \t]*)?)cat[ \t]+"
)
END = r"[ \t]*\n"
HEADERS = tuple(
    re.compile(START + a + r"[ \t]+" + b + END) for a, b in ((DEST, DOC), (DOC, DEST))
)
BYTE_LIMIT = 96 * 1024
BODY_LIMIT = 64 * 1024


@dataclass(frozen=True)
class Literal:
    lead: str
    sep: str | None
    target: str
    op: str
    body: str
    suffix: str
    # An optional linefeed after the closing delimiter belongs to the header.
    eol: bool

    def rewrite(self):
        escaped = self.body.replace("'", "'\\''")
        write = (
            self.lead
            + "printf '%s%.0s' '"
            + escaped
            + "' cat "
            + self.op
            + " "
            + self.target
        )
        return write + "\n" + ("\n" if self.eol else "") + self.suffix


def allowed(name):
    if name.startswith("/") and not name.startswith(
        ("/app/", "/tmp/", "/workspace/", "/work/", "/root/")
    ):
        return False
    return (
        not any(p in (".", "..", ".git") for p in name.removeprefix("./").split("/"))
        or name == "."
    )


def lower(text):
    """Return a literal write if the entire prefix belongs to the grammar."""
    if not isinstance(text, str) or len(text) > BYTE_LIMIT or "\0" in text:
        return
    match = HEADERS[0].match(text) or HEADERS[1].match(text)
    if not match:
        return
    name = match["target"]
    if name == "." or not allowed(name) or (match["dir"] and not allowed(match["dir"])):
        return
    rest = text[match.end() :]
    end = re.search(r"(?m)^" + re.escape(match["tag"]) + r"(?:\n|\Z)", rest)
    if not end:
        return
    body = rest[: end.start()]
    if not body or any(
        (ord(c) < 32 or ord(c) == 127) and c not in "\n\t" for c in body
    ):
        return
    choice = Literal(
        match["lead"],
        match["sep"],
        name,
        match["op"],
        body,
        rest[end.end() :],
        end[0].endswith("\n"),
    )
    try:
        if (
            len(body.encode()) > BODY_LIMIT
            or max(len(text.encode()), len(choice.rewrite().encode())) > BYTE_LIMIT
        ):
            return
    except UnicodeError:
        return
    assert text.count("\n") == choice.rewrite().count("\n")
    return choice
