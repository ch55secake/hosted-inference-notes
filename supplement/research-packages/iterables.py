"""Six more-itertools maintenance exercises. Run only reviewed source in observe()."""

from contextlib import contextmanager
from hashlib import sha256
from importlib.machinery import ModuleSpec
from importlib.util import module_from_spec
from io import BytesIO
from itertools import islice
import json
from pathlib import Path
import sys
from zipfile import ZipFile


_HERE = Path(__file__)
_FILE = 'more_itertools/more.py'
_RECIPES = 'more_itertools/recipes.py'
_TARGET = '<' + _FILE + '>'
_META = json.loads(_HERE.with_suffix('.json').read_text(encoding='utf-8'))
CASES = {
    key: {field: case[field] for field in ('file', 'issue_text')}
    for key, case in _META['cases'].items()
}


def _read_archive():
    data = _HERE.with_suffix('.zip').read_bytes()
    if sha256(data).hexdigest() != _META['zip_sha256']:
        raise ValueError('iterables.zip checksum mismatch')
    with ZipFile(BytesIO(data)) as archive:
        if sorted(archive.namelist()) != sorted(_META['members']):
            raise ValueError('unexpected iterables.zip contents')
        members = {}
        for name, info in _META['members'].items():
            payload = archive.read(name)
            if sha256(payload).hexdigest() != info['sha256']:
                raise ValueError(f'checksum mismatch for {name}')
            members[name] = payload.decode('utf-8')
        return members[_FILE], members[_RECIPES]


_RELEASE, _SIBLING = _read_archive()


def source(key, good=False):
    """Return the isolated pre-fix module or the exact repaired release."""
    case = _META['cases'][key]
    if good:
        return _RELEASE
    text = _RELEASE
    for edit in case['reverse_edits']:
        if text.count(edit['fixed']) != edit['count']:
            raise ValueError(f'unexpected source for {key}')
        text = text.replace(edit['fixed'], edit['start'])
    if sha256(text.encode('utf-8')).hexdigest() != case['starting_sha256']:
        raise ValueError(f'starting source checksum mismatch for {key}')
    return text


@contextmanager
def _loaded(source_text):
    # A private package prevents an ambient more_itertools from supplying recipes.
    root = '_iterables_fixture'
    names = (root, root + '.recipes', root + '.more')
    if any(name in sys.modules for name in names):
        raise RuntimeError('iterables fixture is already active')
    package, recipes, more = (
        module_from_spec(ModuleSpec(name, loader=None, is_package=name == root))
        for name in names
    )
    package.recipes = recipes
    package.more = more
    try:
        sys.modules.update(zip(names, (package, recipes, more)))
        exec(compile(_SIBLING, '<' + _RECIPES + '>', 'exec'), vars(recipes))
        exec(compile(source_text, _TARGET, 'exec'), vars(more))
        yield more
    finally:
        for name in names:
            sys.modules.pop(name, None)


def _observe(check):
    try:
        output = repr(check())
    except Exception as exc:
        frames = []
        tb = exc.__traceback__
        while tb is not None:
            if tb.tb_frame.f_code.co_filename == _TARGET:
                frames.append(tb.tb_lineno)
            tb = tb.tb_next
        return {'output': f'{type(exc).__name__}: {exc}', 'frames': frames}
    return {'output': output, 'frames': []}


def observe(key, source_text):
    """Run the public reproduction, a passing neighbor and ten other checks."""
    checks = _CHECKS[key]
    with _loaded(source_text) as m:
        return [_observe(check) for check in checks(m)]


def _value_chain(m):
    def broken(error, prefix=()):
        yield from prefix
        raise error

    class Rows:
        def __getitem__(self, index):
            if index == 0:
                return 'first'
            raise TypeError('invalid row')

    class Scalar:
        def __iter__(self):
            raise TypeError('cannot be iterated')

    def read_bad(item):
        # The old version emits the input object. Preserve that fact without
        # representing an iterator with its process-specific address.
        return ['<input>' if x is item else x for x in m.value_chain(item, 9)]

    def lazy():
        stream = m.value_chain('ready', broken(TypeError('too early')))
        return next(stream)

    return (
        lambda: len(list(m.value_chain(map(len, ['ok', 7])))),
        lambda: list(m.value_chain(map(len, ['ok', 'abc']))),
        lambda: read_bad(broken(TypeError('before first'))),
        lambda: read_bad(broken(TypeError('after first'), [1, 2])),
        lambda: read_bad(Rows()),
        lambda: read_bad(map(len, [None])),
        lambda: read_bad(broken(ValueError('invalid'), [1])),
        lambda: list(m.value_chain(3, None, False, 2.5)),
        lambda: list(m.value_chain('text', b'bytes', ['end'])),
        lambda: list(m.value_chain([], iter([[1, 2], []]), (3, 4), 5)),
        lambda: read_bad(Scalar()),
        lazy,
    )


def _split(m):
    def unused(*args):
        raise AssertionError('split predicate called')

    def exhausted():
        it = iter([1])
        next(it)
        return list(m.split_when(it, unused, maxsplit=0))

    return (
        lambda: list(m.split_before([], bool, maxsplit=0)),
        lambda: list(m.split_before([0, 1, 2], unused, maxsplit=0)),
        lambda: list(m.split_after(iter(()), bool, maxsplit=0)),
        lambda: list(m.split_when('', lambda a, b: a != b, maxsplit=0)),
        lambda: list(m.split_before((v for v in []), unused, maxsplit=0)),
        exhausted,
        lambda: list(m.split_when(iter([None]), unused, maxsplit=0)),
        lambda: list(m.split_after('abC', unused, maxsplit=0)),
        lambda: list(m.split_before('aBCd', str.isupper, maxsplit=1)),
        lambda: list(m.split_after('aBcD', str.isupper)),
        lambda: list(m.split_when([2, 1, 2, 0], lambda a, b: a > b)),
        lambda: list(m.split_at([], bool, maxsplit=0)),
    )


def _seekable(m):
    def peek_and_read(limit):
        it = m.seekable('ab', maxlen=limit)
        return it.peek(), list(it)

    def repeated():
        it = m.seekable([1, 2, 3], maxlen=0)
        return it.peek(), it.peek(), next(it), list(it)

    def truth(data):
        it = m.seekable(iter(data), maxlen=0)
        return bool(it), bool(it), list(it), bool(it)

    def view():
        it = m.seekable([None, 2], maxlen=0)
        history = it.elements()
        return it.peek('missing'), list(history), list(it), list(history)

    def after_next():
        it = m.seekable('xyz', maxlen=0)
        return next(it), it.peek(), bool(it), list(it)

    def bounded():
        it = m.seekable('abcd', maxlen=2)
        first = next(it)
        second = it.peek()
        return first, second, list(it.elements()), list(it), list(it.elements())

    def at_end():
        it = m.seekable([False], maxlen=0)
        return it.peek('missing'), next(it, 'missing'), it.peek('missing')

    def source_progress():
        raw = iter('abcd')
        it = m.seekable(raw, maxlen=0)
        return it.peek(), it.peek(), list(raw)

    return (
        lambda: peek_and_read(0),
        lambda: peek_and_read(None),
        repeated,
        lambda: truth('xyz'),
        lambda: truth([0]),
        lambda: truth([]),
        view,
        after_next,
        bounded,
        at_end,
        source_progress,
        lambda: m.seekable([], maxlen=0).peek(),
    )


def _zip_broadcast(m):
    class Batch:
        opened = False

        def __init__(self, data=(2, 5)):
            self.data = list(data)

        def __iter__(self):
            if self.opened:
                raise RuntimeError('already opened')
            self.opened = True
            return iter(self.data)

    def count_opens():
        calls = []

        class Reusable:
            def __iter__(self):
                calls.append('open')
                return iter([len(calls)])

        return list(m.zip_broadcast(7, Reusable())), calls

    def as_scalar():
        batch = Batch()
        rows = m.zip_broadcast(batch, [1, 2], scalar_types=(Batch,))
        return [(value is batch, number) for value, number in rows], batch.opened

    return (
        lambda: list(m.zip_broadcast(Batch(), 'row')),
        lambda: list(m.zip_broadcast([2, 5], 'row')),
        lambda: list(m.zip_broadcast(Batch(), 'row', strict=True)),
        lambda: list(m.zip_broadcast(0, Batch(()), strict=True)),
        lambda: list(m.zip_broadcast(Batch([3]), 1, Batch([4]), strict=True)),
        lambda: list(m.zip_broadcast([0], Batch(), strict=True)),
        count_opens,
        as_scalar,
        lambda: list(m.zip_broadcast('az', 5, b'bc', scalar_types=None)),
        lambda: list(m.zip_broadcast(2, None, 'row', b'ab')),
        lambda: list(m.zip_broadcast()),
        lambda: list(m.zip_broadcast([1], iter([2, 3]), strict=True)),
    )


def _bucket(m):
    def fruits():
        return m.bucket(['plum', 'pear', 'apple'], key=lambda fruit: fruit[0])

    def contains(letter):
        b = fruits()
        return letter in b, sorted(b)

    def read(letter):
        b = fruits()
        return list(b[letter]), sorted(b), list(b['a']), list(b['p'])

    def empty():
        b = m.bucket([], key=str)
        return 'a' in b, list(b['b']), list(b)

    def repeated_miss():
        b = fruits()
        return 'x' in b, list(b['x']), 'y' in b, sorted(b)

    def exhausted():
        b = fruits()
        keys = sorted(b)
        return keys, 'x' in b, sorted(b), list(b['p'])

    def direct_hit():
        b = m.bucket(iter('aaaa'), key=str)
        return next(b['a']), list(b), list(b['a']), list(b)

    def validate():
        b = m.bucket('abc', key=str, validator=lambda k: k != 'b')
        return 'b' in b, list(b['b']), sorted(b)

    def numbers():
        b = m.bucket(range(5), key=lambda x: x % 2)
        return list(b[3]), sorted(b), list(b[0]), list(b[1])

    def lookahead():
        b = fruits()
        return 'a' in b, 'a' in b, list(b['a']), list(b['p']), sorted(b)

    def simultaneous():
        b = fruits()
        p = b['p']
        return next(p), 'z' in b, list(p), list(b['a']), sorted(b)

    return (
        lambda: contains('x'),
        lambda: contains('p'),
        lambda: read('x'),
        lambda: read('p'),
        empty,
        repeated_miss,
        exhausted,
        direct_hit,
        validate,
        numbers,
        lookahead,
        simultaneous,
    )


def _ichunked(m):
    def nonpositive(data, size):
        # Even one emitted chunk is wrong here. Bound both levels in case
        # a proposed repair yields an endless sequence of empty chunks.
        stream = m.ichunked(data, size)
        return [list(islice(chunk, 2)) for chunk in islice(stream, 2)]

    def zero():
        it = iter('abc')
        return nonpositive(it, 0), list(it)

    def reversed_reads():
        chunks = list(m.ichunked(iter(range(7)), 3))
        return [list(chunk) for chunk in reversed(chunks)]

    def partial_read():
        source = iter('abcdefg')
        chunks = m.ichunked(source, 3)
        first = next(chunks)
        head = next(first)
        second = next(chunks)
        return head, list(second), list(first), list(map(list, chunks))

    def lazy():
        it = iter('abcde')
        chunks = m.ichunked(it, 3)
        first = next(chunks)
        return next(first), list(it)

    class Unopened:
        def __iter__(self):
            raise AssertionError('input was opened')

    return (
        lambda: nonpositive('abc', 0),
        lambda: list(map(list, m.ichunked('abc', 2))),
        zero,
        lambda: nonpositive([], 0),
        lambda: nonpositive(Unopened(), 0),
        lambda: nonpositive([], -1),
        lambda: nonpositive('abc', -2),
        lambda: nonpositive(Unopened(), -1),
        lambda: list(map(list, m.ichunked([None, False, 0], 1))),
        reversed_reads,
        partial_read,
        lazy,
    )


_CHECKS = {
    'i_value_chain': _value_chain,
    'i_split': _split,
    'i_seekable': _seekable,
    'i_zip_broadcast': _zip_broadcast,
    'i_bucket': _bucket,
    'i_ichunked': _ichunked,
}
