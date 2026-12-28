"""Pure, fail-closed display compression for CodeGraph 1.6.7 structural prompt hooks.

Call render() with an authorized, same-request query, full exploration text,
the raw hook stdout, exact repository-relative source texts, and a deterministic
token counter. No source is read from disk. A changed result is a single deletion
and contiguous extension. Failure returns the original hook without diagnostics
containing any input data. Requires Python 3.10 or newer.
"""
from collections.abc import Callable, Mapping
from dataclasses import dataclass
import re

CAP = 9_000  # ECMAScript String.slice units, not Python characters.
OPENING = (
    '<codegraph_context note="Structural context from CodeGraph for this prompt — '
    'treat returned source as already read; call codegraph_explore for more.">\n'
)
CLOSING = '\n</codegraph_context>'
TRAILER = '\n…(truncated; call codegraph_explore for the rest)' + CLOSING
LEAD = '**Exploration: '
SECTION = '\n**Source Code**\n'
# ECMAScript whitespace for trim() and the two query spelling rules.
WS = ('\t\n\v\f\r \xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006'
      '\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff')
_LANG = {'py': 'python', 'pyi': 'python', 'go': 'go', 'rs': 'rust',
         'js': 'javascript', 'mjs': 'javascript', 'cjs': 'javascript', 'jsx': 'javascript'}
_NAME = re.compile(r'^\*\*`([^`\r\n]+)`\*\*(?: — [^\r\n]*)?$')
_ROW = re.compile(r'([1-9][0-9]{0,11})\t(.*)')
_GAP = re.compile(r'\.\.\. \(gap(?:: .+)?\) \.\.\.')
_ELIDED = re.compile(r'… lines ([0-9]+-[0-9]+) of `[^`]+` elided — codegraph_explore `([^`]+):\1` returns them')
_SIG = re.compile(r'… \+[0-9]+ more \(signatures elided\)')
Row = tuple[str, int]
Counter = Callable[[str], int]


@dataclass(frozen=True)
class Counts:
    utf8: int
    utf16: int
    codepoints: int
    tokens: int

    def fits(self, limit: 'Counts') -> bool:
        return (self.utf8 <= limit.utf8 and self.utf16 <= limit.utf16
                and self.codepoints <= limit.codepoints and self.tokens <= limit.tokens)


@dataclass(frozen=True)
class Budgets:
    raw: Counts
    trimmed: Counts

    def fits(self, limit: 'Budgets') -> bool:
        return self.raw.fits(limit.raw) and self.trimmed.fits(limit.trimmed)


@dataclass(frozen=True)
class Splice:
    """Zero-based UTF-8 byte offsets into the supplied unwrapped exploration."""
    delete_start: int
    delete_length: int
    old_end: int
    new_end: int


@dataclass(frozen=True)
class Result:
    text: str
    reason: str
    before_rows: tuple[Row, ...] = ()
    after_rows: tuple[Row, ...] = ()
    before: Budgets | None = None
    after: Budgets | None = None
    splice: Splice | None = None

    @property
    def changed(self) -> bool:
        return self.splice is not None


@dataclass(frozen=True)
class _Line:
    key: Row
    stop: int
    visible: int


class _Abstain(Exception):
    pass


def _require(ok: bool, why: str) -> None:
    if not ok:
        raise _Abstain(why)


def _utf16(text: str) -> int:
    return len(text.encode('utf-16-le')) // 2


def _counts(text: str, counter: Counter) -> Counts:
    size = len(text.encode('utf-8'))
    try:
        n = counter(text)
    except Exception:
        raise _Abstain('counter_error') from None
    _require(type(n) is int and n >= 0, 'counter_error')
    return Counts(size, _utf16(text), len(text), n)


def _measure(text: str, counter: Counter) -> Budgets:
    raw = _counts(text, counter)
    trimmed = text.strip(WS)
    return Budgets(raw, raw if trimmed == text else _counts(trimmed, counter))


def _echo(text: str) -> str:
    """Mirror reminder stripping and the two CodeGraph spelling substitutions."""
    closer = '</system-reminder>'
    pos = text.rfind(closer)
    if pos >= 0:
        end = pos + len(closer)
        pattern = '<system-reminder(?:[' + WS + '][^<>]*)?>.*?</system-reminder>'
        text = re.sub(pattern, '\n', text[:end], flags=re.DOTALL) + text[end:]
    text = text.strip(WS)
    stop = re.escape(WS) + r',()\[\]'
    text = re.sub(r'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_@]*)/([0-9]{1,3})(?=$|['
                  + stop + '/])', r'\1', text)
    return re.sub('(^|[' + stop + '])(?!(?:kind|lang|language|path|name):)'
                  r'([a-z_][A-Za-z0-9_@]*):([A-Za-z_][A-Za-z0-9_@]*)(?=$|['
                  + stop + '])', r'\1\2.\3', text)


def _path_language(name: str) -> str:
    _require(0 < len(name) <= 4096 and not any(c in name for c in '\\:`')
             and not any(ord(c) < 32 or ord(c) == 127 for c in name)
             and all(p not in ('', '.', '..') for p in name.split('/')), 'unsafe_path')
    lang = _LANG.get(name.rpartition('.')[2].lower()) if '.' in name.rsplit('/', 1)[-1] else None
    _require(lang is not None, 'unsupported_language')
    return lang


def _rows(full: str, start: int, sources: Mapping[str, str]) -> list[_Line]:
    """Validate each numbered block, including rows beyond any proposed cutoff."""
    section = full.find(SECTION, start)
    _require(section >= 0 and full.find(SECTION, section + 1) < 0, 'source_section')
    pos = section + len(SECTION)
    rows = []
    cache = {}
    total_size = 0
    path = None
    active = False
    fence = None
    unrecognized = False
    for line in full[pos:].split('\n'):
        stop = pos + len(line)
        pos = stop + 1
        if not active:
            name = _NAME.fullmatch(line)
            if name:
                _require(path is None and not unrecognized, 'source_layout')
                path = name[1]
                fence = '```' + _path_language(path)
                _require(path in sources, 'missing_path')
                if path not in cache:
                    source = sources[path]
                    _require(type(source) is str, 'source_type')
                    total_size += len(source)
                    _require(len(cache) < 128 and len(source) <= 4_194_304
                             and total_size <= 16_777_216 and source.count('\n') <= 200_000,
                             'source_size')
                    source.encode('utf-8')
                    cache[path] = source.split('\n')
            elif not line:
                continue
            elif path is not None:
                _require(line == fence, 'wrong_fence')
                active = True
            elif line.startswith(('```', '**`')) or _ROW.fullmatch(line):
                raise _Abstain('source_layout')
            elif not line.startswith('> The code below is the **verbatim, current on-disk source**'):
                # Ordinary epilogues may follow the final block. They cannot
                # be carried into a new output in front of a later source block.
                unrecognized = True
            continue

        if line == '```':
            active = False
            path = None
            continue
        if not line or _GAP.fullmatch(line) or _SIG.fullmatch(line):
            continue
        omitted = _ELIDED.fullmatch(line)
        if omitted and omitted[2] == path:
            continue
        row = _ROW.fullmatch(line)
        _require(row is not None, 'unexpected_source_text')
        n = int(row[1])
        original = cache[path]
        _require(n <= len(original) and row[2] == original[n - 1], 'stale_row')
        if n == len(original) and not original[-1]:
            # CodeGraph numbers the empty split element after a terminal LF.
            # Keep those bytes, never count them as a physical source line.
            continue
        rows.append(_Line((path, n), stop, stop - int(line.endswith('\r'))))
    _require(not active and path is None, 'open_fence')
    return rows


def render(query: str, exploration: str | None, hook: str, sources: Mapping[str, str],
           count_tokens: Counter) -> Result:
    """Return a verified extension, or the unchanged original hook and a reason.

    All inputs must be trusted to belong to the same invocation and authorized
    for display. Counter must be a deterministic, local, nonnegative int-valued
    callable. Rows are empty if the original could not be verified. No tool or
    filesystem access occurs here. Pass original text without newline conversion.
    """
    if type(hook) is not str:
        raise TypeError('hook must be a string')
    before = None
    observed = ()

    def keep(reason: str) -> Result:
        return Result(hook, reason, observed, observed, before, before)

    try:
        _require(len(hook) <= 32_768, 'hook_size')
        before = _measure(hook, count_tokens)
        old = hook.strip(WS)
        _require(bool(old), 'silent')
        _require(old.startswith(OPENING) and old.endswith(CLOSING), 'wrapper')
        _require(type(exploration) is str and bool(exploration), 'no_exploration')
        _require(type(query) is str and isinstance(sources, Mapping), 'invalid_input')
        _require(len(query) <= 32_768 and len(exploration) <= 262_144, 'input_size')
        query.encode('utf-8')
        full = exploration
        units = full.encode('utf-16-le')
        truncated = len(units) > CAP * 2
        try:
            prefix = units[:CAP * 2].decode('utf-16-le')
        except UnicodeDecodeError:
            return keep('split_surrogate')
        _require(old == OPENING + prefix + (TRAILER if truncated else CLOSING), 'prefix_mismatch')
        _require('</codegraph_context>' not in full and '<codegraph_context' not in full,
                 'ambiguous_wrapper')
        echoed = _echo(query)
        _require(bool(echoed), 'empty_query')
        header = LEAD + echoed + '**\n'
        location = prefix.find(header)
        _require(location >= 0 and (not location or prefix[location - 1] == '\n')
                 and full.count(LEAD) == 1 and '**Source Code**' not in prefix[:location],
                 'ambiguous_header')
        first = location + len(LEAD)
        last = first + len(echoed)
        rows = _rows(full, last + 2, sources)
        old_keys = {line.key for line in rows if line.visible <= len(prefix)}
        observed = tuple(sorted(old_keys))
        _require(truncated, 'uncut')
        _require(echoed in query, 'not_literal')
        first_new = next((r.stop for r in rows if r.stop > len(prefix) and r.key not in old_keys), None)
        _require(first_new is not None, 'no_new_row')
        left = hook[:len(hook) - len(hook.lstrip(WS))]
        right = hook[len(hook.rstrip(WS)):]
        lead = left + OPENING + full[:first]
        # Token counts need not be monotone. Check the longest candidates first,
        # discarding only those that already fail a scalar length constraint.
        for row in reversed(rows):
            point = row.stop
            if point < first_new:
                break
            if point - len(prefix) > len(echoed):
                continue
            candidate = lead + full[last:point] + TRAILER + right
            if len(candidate.encode('utf-8')) > before.raw.utf8 or _utf16(candidate) > before.raw.utf16:
                continue
            after = _measure(candidate, count_tokens)
            if not after.fits(before):
                continue
            new_keys = {item.key for item in rows if item.stop <= point}
            if not old_keys < new_keys:
                continue
            cut = Splice(len(full[:first].encode()), len(echoed.encode()),
                         len(prefix.encode()), len(full[:point].encode()))
            return Result(candidate, 'extended', observed, tuple(sorted(new_keys)), before, after, cut)
        return keep('budgets')
    except _Abstain as reason:
        return keep(reason.args[0])
    except UnicodeError:
        return keep('invalid_unicode')
