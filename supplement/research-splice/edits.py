"""Interpret one ordinary proposed range. Never execute a proposed change here."""
import ast
from dataclasses import dataclass
import re
import textwrap


@dataclass(frozen=True)
class Edit:
    # Half open, zero based, on the original. Hints can lie outside the file.
    start: int
    stop: int
    lines: tuple[str, ...]


def unfence(text):
    """Allow one Markdown wrapper. Retain leading spaces, including on line one."""
    if m := re.search(r'(?m)^\s*```(?:python3?|py|diff)?[ \t]*\n([\s\S]*?)^[ \t]*```[ \t]*$', text):
        return m.group(1).strip('\n')
    return text.strip('\n')


def unnumber(lines):
    if all(not line.strip() or re.match(r'^\s*\d+\|', line) for line in lines):
        return tuple(re.sub(r'^\s*\d+\|', '', line) for line in lines)
    return tuple(lines)


def parse(text):
    raw = text.replace('\r\n', '\n').strip('\n')
    if not re.match(r'^\s*\d+\s*:', raw):
        raw = unfence(raw)
    line, _, body = raw.partition('\n')
    if match := re.fullmatch(r'\s*(\d{1,5})\s*:\s*(\d{1,5})\s*', line):
        i, j = map(int, match.groups())
        return Edit(i-1, j, unnumber(unfence(body).splitlines()))
    return None


def padding(s):
    return s[:len(s)-len(s.lstrip(' \t'))]


def variants(lines, indents):
    """Return the proposed block verbatim, then uniform reindentations."""
    yield 'raw', lines
    if not lines:
        return
    body = textwrap.dedent('\n'.join(lines)).split('\n')
    for ind in dict.fromkeys(indents):
        out = tuple(ind + s if s.strip() else '' for s in body)
        if out != lines:
            yield 'indent', out


def render(src, i, j, block):
    return '\n'.join((*src[:i], *block, *src[j:])) + '\n'


def direct(src, hint):
    if hint and 0 <= hint.start <= hint.stop <= len(src):
        return render(src, hint.start, hint.stop, hint.lines)


def pair(text, src):
    """A single unique search block. Fall back to a uniform indent adjustment."""
    raw = unfence(text)
    m = re.search(r'(?ms)^[ \t]*<{3,}\s*SEARCH[ \t]*\n(.*?)^\s*={3,}[ \t]*\n(.*?)^[ \t]*>{3,}[ \t]*REPLACE[ \t]*$',raw)
    if not m:
        return
    orig, rep = (s.rstrip('\n').splitlines() for s in m.groups())
    if not orig:
        return
    for dedent in (False, True):
        def norm(lines):
            s = '\n'.join(lines)
            return (textwrap.dedent(s) if dedent else s).rstrip()
        sites = [i for i in range(len(src)-len(orig)+1) if norm(src[i:i+len(orig)]) == norm(orig)]
        if len(sites) == 1:
            i = sites[0]
            if dedent:
                rep = [padding(src[i])+s if s.strip() else '' for s in textwrap.dedent('\n'.join(rep)).splitlines()]
            return render(src, i, i+len(orig), rep)


def choices(src, hint):
    """Yield alternative placements in order of increasing endpoint error."""
    if not hint:
        return
    n = len(src)
    a, b, block = hint.start, hint.stop, hint.lines
    # Search by endpoint distance, preferring replacements of similar size.
    coords = sorted(((i, j) for i in range(n+1) for j in range(i,n+1)),
                    key=lambda ij: (abs(ij[0]-a) + abs(ij[1]-b),
                                    abs(ij[1]-ij[0]-len(block)), ij))
    seen = {direct(src, hint), render(src, 0, 0, ())}
    for i,j in coords:
        first = padding(src[i]) if i<n else ''
        before = padding(src[i-1]) if i else ''
        if i and src[i-1].strip().endswith(':'):
            before += '    '
        for mode, repl in variants(block, (first, before)):
            code = render(src,i,j,repl)
            if code in seen:
                continue
            seen.add(code)
            try:
                ast.parse(code)
            except (SyntaxError, ValueError, RecursionError):
                continue
            yield code, dict(shift=abs(i-a)+abs(j-b), indent=mode!='raw', lo=i-a, hi=j-b)
