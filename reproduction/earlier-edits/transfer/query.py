"""Looser, still inert, repository inspection screen. Never a safety classifier."""

import re

import lexical as lx

GIT_OPTIONS = {
    "status": r"--(?:porcelain(?:=v[12])?|short|branch|show-stash|untracked-files(?:=(?:no|normal|all))?)|-[sbu]+",
    "ls-files": r"--(?:stage|others|exclude-standard|cached|modified|deleted)|-[somdc]+",
    "log": r"--(?:oneline|no-merges|stat|all|no-decorate|decorate|name-only|name-status|graph|no-color|max-count=\d+)|-[0-9n]+",
    "diff": r"--(?:stat|numstat|cached|no-color|shortstat|name-only|staged|name-status|check)|-U\d+",
    "rev-parse": r"--(?:show-toplevel|abbrev-ref|short|is-inside-work-tree)",
    "show": r"--(?:stat|oneline|name-only|no-patch|no-color)|-[s]+",
    "grep": r"-[0-9inIHEFlG]+",
}


def extended(a, piped, here):
    part = lx.classify(a, piped, here)
    if part.kind != "unknown" or not a or here:
        return part
    if a[0] == "git" and len(a) > 1 and a[1] in GIT_OPTIONS:
        rx = GIT_OPTIONS[a[1]]
        if all(w == "--" or lx.operand(w) or re.fullmatch(rx, w) for w in a[2:]):
            return lx.Part("search" if a[1] == "grep" else "listing")
    if a[0] in ("grep", "rg", "fgrep", "egrep"):
        if any(
            x.startswith(("--pre", "--hostname-bin", "--search-zip", "--pre-glob"))
            for x in a
        ):
            return part
        rest = [
            v
            for v in a[1:]
            if v
            not in (
                "--no-filename",
                "--line-buffered",
                "--files-without-match",
                "--binary-files=without-match",
            )
            and not re.fullmatch(r"--exclude(?:-dir)?=[-a-zA-Z0-9*/_.]+", v)
        ]
        return lx.search(rest, piped)
    if a[0] == "wc" and piped and set(a[1:]) <= set(("-l", "-c")):
        return lx.Part("filter")
    return part


def kind(s, wide=True):
    q = lx.shell(s, judge=extended if wide else lx.classify)
    if q.pure:
        if "display" in q.labels:
            return "view"
        if "search" in q.labels:
            return "search"
        return "list"
    for key in ("mutation", "test_build", "code", "other"):
        if key in q.labels:
            return key
    return "unknown"


WRITER = re.compile(
    r"\.(?:write(?:_bytes|_text|lines)?|writelines)\s*\(|\bopen\s*\([^\n]{0,384}[,=]\s*[\x27\x22](?:[wax]|r\+)|\b(?:writeFile|writeFileSync|writeFileAsync|File\.write)\s*\("
)


def probable(q):
    return q.kind == "mutation" or (
        q.kind == "code" and bool(WRITER.search(q.command[:131072]))
    )
