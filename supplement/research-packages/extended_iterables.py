"""Additional public-API observations for the six iterable exercises.

Run only on trusted module text. Each call enters the fixture's fresh package.
Checks are indexed by their order below, starting at zero. No expected answers
are embedded. Compare observe(key, iterables.source(key, good)) for both flags.
"""

from itertools import accumulate, chain, islice, starmap
from operator import add, mul

import iterables


def _outcome(check):
    try:
        return repr(check())
    except Exception as exc:
        return f'{type(exc).__name__}: {exc}'


def _take(stream, limit=12):
    return list(islice(stream, limit))


def _unused(*args):
    raise AssertionError('unexpected call')


class _Logged:
    """Record opening separately from pulling, including for empty inputs."""

    def __init__(self, data):
        self.data = data
        self.events = []

    def __iter__(self):
        self.events.append('open')
        return self._read()

    def _read(self):
        for item in self.data:
            self.events.append(item)
            yield item


def _value_chain(m):
    # Replacing the input by a tag makes an accidentally emitted iterator
    # visible without exposing its address. Keep the text on both sides.
    def read(source):
        return [
            '<argument>' if value is source else value
            for value in islice(m.value_chain('start', source, 'end'), 12)
        ]

    class RowError(TypeError):
        pass

    def bad_row(value):
        if value == 3:
            raise RowError('bad third record')
        return value

    class GeneratorRows:
        def __iter__(self):
            raise TypeError('failure in generator body')
            yield  # Distinguish an error on first pull from one in iter().

    class Sequence:
        def __init__(self, n, error=IndexError):
            self.n = n
            self.error = error

        def __getitem__(self, i):
            if i == self.n:
                raise self.error('row lookup')
            return i

    class Scalar:
        __iter__ = None
        __getitem__ = _unused

    class InvalidIterator:
        def __iter__(self):
            return 3

    class Text(str):
        __iter__ = _unused

    class Binary(bytes):
        __iter__ = _unused

    def interrupted():
        # A failed map callback leaves a recoverable source, but the chain
        # should propagate the error and should never open the next argument.
        source = map(bad_row, [1, 2, 3, 4])
        tail = _Logged([5])
        stream = m.value_chain(source, tail)
        head = _take(stream, 2)
        step = _outcome(lambda: next(stream) is source)
        return head, step, _take(stream), _take(source), tail.events

    def lazy():
        source = _Logged([1, 2, 3])
        tail = _Logged([4])
        stream = m.value_chain(0, map(bad_row, source), tail)
        return _take(stream, 3), source.events, tail.events

    def reuse():
        source = iter([False, None, ''])
        return _take(m.value_chain(source, [], source, 'done'))

    def nested():
        source = map(bad_row, [3])
        inner = m.value_chain([7], source)
        outer = m.value_chain(inner, 'end')
        return ['<inner input>' if v is source else v for v in islice(outer, 8)]

    return (
        # Several different iteration protocols fail after acquisition.
        lambda: read(filter(lambda x: x > 0, [1, -2, None])),
        lambda: read(starmap(add, [(1, 2), ('x', 3)])),
        lambda: read(accumulate([2, 5, None], mul)),
        lambda: read(chain([0], map(lambda row: row[0], [None]))),
        lambda: read(map(bad_row, range(5))),
        lambda: read(GeneratorRows()),
        lambda: read(Sequence(0, TypeError)),
        lambda: read(Sequence(3, TypeError)),
        lambda: read(iter(map(bad_row, [1, 3]).__next__, 10)),
        nested,
        lambda: read(islice(map(bad_row, [1, 2, 3, 4]), 2, 4)),
        interrupted,
        # Other failures, scalar lookup, single-level flattening and laziness.
        lambda: read(map(int, ['1', 'broken'])),
        lambda: read(Sequence(1, RuntimeError)),
        lambda: read(Scalar()),
        lambda: read(InvalidIterator()),
        lambda: _take(m.value_chain(Text('xY'), Binary(b'aB'), '', b'')),
        lambda: _take(m.value_chain(bytearray(b'ab'), memoryview(b'CD'))),
        lambda: _take(m.value_chain({'a': 9, 'b': 8}, [[1], [], (2, 3)])),
        lambda: read(Sequence(3)),
        lambda: _take(m.value_chain()),
        lambda: _take(m.value_chain((), range(0), (None,), '', 0, False)),
        reuse,
        lazy,
    )


def _split(m):
    class SinglePass:
        # Zero splits must not depend on truth testing or reiteration.
        __bool__ = _unused

        def __init__(self, data):
            self.data = data

        def __iter__(self):
            if self.data is None:
                raise AssertionError('reopened')
            data, self.data = self.data, None
            return iter(data)

    def rejected(split):
        source = _Logged([0, None, False])
        result = split(filter(bool, source), _unused, maxsplit=0)
        before = list(source.events)
        return before, _take(result), source.events

    def nested(split):
        # Feed a consumed group iterator to a second, disabled split.
        groups = m.split_after('ab', str.islower)
        head = _take(groups, 2)
        return head, _take(split(groups, _unused, 0))

    def broken(split):
        # Even the first group needs the full input when splits are disabled.
        source = map(int, ['0', '1', 'bad'])
        return next(split(source, _unused, maxsplit=0), 'missing')

    def limited(split):
        calls = []

        def boundary(*values):
            calls.append(values)
            return True

        result = _take(split(iter('abcd'), boundary, maxsplit=1))
        return result, calls

    # Seven independent examples per reported function, in the order below.
    for split in (m.split_before, m.split_after, m.split_when):
        yield lambda split=split: _take(split(SinglePass(()), _unused, 0))
        yield lambda split=split: rejected(split)
        yield lambda split=split: nested(split)
        yield lambda split=split: _take(
            split(SinglePass([[], None, False, 0]), _unused, 0)
        )
        yield lambda split=split: broken(split)
        yield lambda split=split: limited(split)
        yield lambda split=split: _take(split(filter(bool, [0, '']), _unused))
    # split_at deliberately retains both empty edge groups and separators.
    yield lambda: _take(m.split_at(iter(()), _unused, 0, keep_separator=True))
    yield lambda: _take(m.split_at(':a:', lambda x: x == ':', keep_separator=True))
    yield lambda: _take(m.split_at(SinglePass('::'), _unused, maxsplit=0))


def _seekable(m):
    def trace(data, limit, *steps):
        # Snapshot the same live public cache view throughout each sequence.
        stream = m.seekable(iter(data), maxlen=limit)
        view = stream.elements()
        results = []
        for step in steps:
            if step == 'peek':
                result = stream.peek(default='empty')
            elif step == 'bool':
                result = bool(stream)
            elif step == 'read':
                result = next(stream, 'empty')
            elif step == 'rest':
                result = _take(stream)
            elif step == 'index':
                result = _outcome(lambda: stream[-1])
            else:
                operation, distance = step
                result = getattr(stream, operation)(distance)
            results.append((result, list(view)))
        return results

    def pulls():
        raw = _Logged([10, 20, 30])
        stream = m.seekable(raw, maxlen=0)
        steps = (
            lambda: stream.peek('end'),
            lambda: bool(stream),
            lambda: next(stream, 'end'),
        )
        return [(step(), list(raw.events)) for step in steps * 2]

    def identity():
        marker = []
        stream = m.seekable([marker], maxlen=0)
        head = stream.peek()
        head.append('edited')
        return head is marker, bool(stream), next(stream, None) is marker, marker

    def two_sources():
        left = m.seekable('abc', 0)
        right = m.seekable('XYZ', 0)
        return left.peek(), right.peek(), _take(zip(left, right, strict=True))

    def stack():
        inner = m.seekable([0, 1, 2, 3], 0)
        outer = m.seekable(inner, 0)
        return bool(outer), outer.peek(), _take(outer), list(inner.elements())

    def guarded_reads():
        # Cap the loop even for repairs that never report exhaustion.
        stream = m.seekable([None, 0, [], ''], 0)
        rows = []
        for _ in range(6):
            if not stream:
                break
            rows.append((stream.peek('end'), next(stream, 'end')))
        return rows

    def recover():
        stream = m.seekable(map(int, ['bad', '2', '3']), 0)
        return _outcome(stream.peek), stream.peek(), _take(stream)

    def defaults():
        marker = []
        stream = m.seekable([], 0)
        return stream.peek(marker) is marker, stream.peek(None), bool(stream)

    def exhausted():
        stream = m.seekable([1], 0)
        next(stream)
        return stream.peek()

    return (
        # A pending value must survive lookahead, index queries and seeking.
        lambda: trace([None], 0, 'bool', 'peek', 'read', 'bool'),
        lambda: trace(['', False], 0, 'peek', 'bool', 'peek', 'rest'),
        lambda: trace('abcde', 0, 'read', 'bool', 'peek', 'read', 'peek', 'rest'),
        lambda: trace('ab', 0, 'peek', 'index', 'read', 'index', 'rest'),
        lambda: trace('abcd', 0, 'peek', ('seek', 0), 'read', 'rest'),
        lambda: trace('abcde', 0, 'bool', ('seek', 2), 'peek', 'rest'),
        lambda: trace('abcde', 0, 'peek', ('relative_seek', 2), 'rest'),
        lambda: trace('abc', 0, 'read', 'peek', ('relative_seek', -1), 'rest'),
        lambda: trace('abc', 0, ('seek', 1), 'bool', 'read', 'rest'),
        lambda: trace('abc', 0, 'peek', 'read', 'peek', 'read', 'bool', 'rest'),
        pulls,
        identity,
        two_sources,
        stack,
        guarded_reads,
        recover,
        # Empty streams, forwarding without lookahead and cacheful replay.
        defaults,
        exhausted,
        lambda: trace('abc', 0, 'read', ('seek', 0), 'rest', 'bool'),
        lambda: trace('abc', 0, ('seek', 10), 'bool', 'peek', 'rest'),
        lambda: trace('abcd', 1, 'peek', 'read', 'peek', 'index', 'rest'),
        lambda: trace('abcd', 2, 'rest', ('seek', 0), 'peek', 'rest'),
        lambda: trace('abcde', 3, 'read', 'peek', ('relative_seek', -1), 'rest'),
        lambda: trace('abc', None, 'bool', 'rest', ('seek', 1), 'peek', 'rest'),
    )


def _zip_broadcast(m):
    def columns(*data, strict=False):
        # The event logs distinguish the wrong number of opens even when
        # a subsequent length error or empty column obscures the output.
        columns = [_Logged(values) for values in data]
        args = ['<']
        for column in columns:
            args.extend((column, None))
        rows = _outcome(lambda: _take(m.zip_broadcast(*args, strict=strict)))
        return rows, [column.events for column in columns]

    def lazy():
        column = _Logged('abcd')
        rows = m.zip_broadcast(None, column, 0)
        before = list(column.events)
        return before, next(rows), column.events

    def aliased():
        # Reusable input in two positions should supply two columns.
        column = _Logged('xy')
        rows = m.zip_broadcast(column, b'|', column, strict=True)
        return _take(rows), column.events

    class Drain:
        # Reopening silently changes data instead of raising an exception.
        def __init__(self):
            self.values = [3, 1]

        def __iter__(self):
            values, self.values = self.values, []
            return iter(values)

    class FalseIterator:
        def __init__(self):
            self.values = iter([2, 3])

        def __bool__(self):
            return False

        def __iter__(self):
            return self

        def __next__(self):
            return next(self.values)

    class Source:
        def __init__(self):
            self.opens = 0

        def __iter__(self):
            self.opens += 1
            return FalseIterator()

    def false_iterator():
        column = Source()
        return _take(m.zip_broadcast(0, column)), column.opens

    def nested():
        source = _Logged('ab')
        inner = m.zip_broadcast(source, 1)
        outer = m.zip_broadcast(inner, '!', [4, 5], strict=True)
        return _take(outer), source.events

    def forced_scalar():
        scalar = _Logged([8])
        rows = m.zip_broadcast(scalar, 'ab', scalar_types=(_Logged,))
        return [(a is scalar, b) for a, b in islice(rows, 4)], scalar.events

    class NotIterable:
        def __iter__(self):
            raise TypeError('scalar')

    def rejected():
        scalar = NotIterable()
        rows = m.zip_broadcast([1, 2], scalar, strict=True)
        return [(a, b is scalar) for a, b in islice(rows, 4)]

    class BadOpen:
        def __iter__(self):
            raise LookupError('source missing')

    def sharing():
        source = iter(range(6))
        return _take(m.zip_broadcast(source, '-', source, strict=True))

    return (
        lambda: columns([0, 1], 'abc'),
        lambda: columns([None], [2], [3], strict=True),
        lambda: columns('ab', 'x', strict=True),
        lambda: columns('a', 'xy', strict=True),
        lambda: columns((), ()),
        lambda: columns('abc', (), 'xyz'),
        lazy,
        aliased,
        lambda: _take(m.zip_broadcast(Drain(), True)),
        lambda: _take(m.zip_broadcast('xy', Drain(), scalar_types=None, strict=True)),
        false_iterator,
        nested,
        # Scalar overrides and failures at opening versus in the row data.
        forced_scalar,
        rejected,
        lambda: _take(m.zip_broadcast(2, BadOpen())),
        lambda: _take(m.zip_broadcast('x', map(add, [1], ['bad']))),
        sharing,
        lambda: _take(m.zip_broadcast('xy', [1], scalar_types=(list,))),
        lambda: _take(m.zip_broadcast(b'az', 'xy', None, scalar_types=())),
        lambda: _take(m.zip_broadcast('xy', b'az', scalar_types=(str,))),
        lambda: _take(m.zip_broadcast([], [], 'empty', strict=True)),
        lambda: _take(m.zip_broadcast(None, False, '', b'', strict=True)),
        lambda: _take(m.zip_broadcast('a', [1], 'b', [2], [3, 4], strict=True)),
        lambda: _take(m.zip_broadcast(range(2), {'x': 0, 'y': 1}, bytearray(b'ab'))),
    )


def _bucket(m):
    def keys(b):
        # The report concerns key membership, independent of iteration order.
        return sorted(_take(b), key=repr)

    def probe(data, key, query, *, read=False, validator=None):
        b = m.bucket(data, key, validator=validator)
        result = _take(b[query]) if read else query in b
        before = keys(b)
        groups = [(k, _take(b[k])) for k in before]
        return result, before, groups, keys(b)

    def missing_after_partial():
        b = m.bucket(range(8), lambda i: i % 3)
        first = b[1]
        return next(first), _take(b[5]), _take(first), keys(b), _take(b[0])

    def after_drain():
        b = m.bucket('AaBB', str.lower)
        values = _take(b['b']) + _take(b['a'])
        return values, keys(b), 'other' in b, _take(b['missing']), keys(b)

    def repeated():
        source = _Logged([0, 1, 2, 3, 4])
        b = m.bucket(source, lambda i: i // 2)
        checks = [i in b for i in [1, 5, 1, 0, 5, 2]]
        return checks, source.events, keys(b), _take(b[1])

    def untouched():
        source = _Logged('xyz')
        b = m.bucket(source, str)
        unused = b['absent']
        before = list(source.events)
        return before, keys(b), _take(unused), keys(b)

    def live_keys():
        # A miss must not invalidate ongoing iteration over actual keys.
        b = m.bucket('xyzz', str)
        iterator = iter(b)
        first = next(iterator)
        miss = 'absent' in b
        return miss, sorted([first, *_take(iterator)]), keys(b)

    def interleaved():
        b = m.bucket(range(7), lambda i: i % 2)
        even = b[0]
        other = b[0]
        odd = b[1]
        return next(even), next(odd), next(other), _take(even), _take(odd), keys(b)

    def lazy():
        source = _Logged(['Aa', 'bb', 'Ab', 'Cc'])
        b = m.bucket(source, lambda s: s[0].lower())
        result = 'b' in b, 'b' in b, next(b['b'])
        return result, list(source.events), _take(b['a']), keys(b)

    def invalid():
        source = _Logged([0, -1, 2, -2])
        b = m.bucket(source, int, validator=lambda n: n >= 0)
        rejected = -1 in b, _take(b[-2])
        return rejected, list(source.events), keys(b), _take(b[2])

    class Validator:
        def __bool__(self):
            return False

        def __call__(self, key):
            return key % 2 == 1

    def only_direct():
        # Keys remain present even when every item bypassed storage.
        b = m.bucket('wxyz', str)
        rows = [(next(b[k]), k in b) for k in 'wxyz']
        return rows, keys(b)

    def equal_keys():
        b = m.bucket([False, True, 0, 1], lambda x: x)
        return _take(b[False]), _take(b[True]), keys(b), 0 in b

    def partition():
        rows = m.split_after('a.b.cc', lambda s: s == '.')
        b = m.bucket(rows, len)
        return next(b[2]), 2 in b, _take(b[2]), keys(b)

    return (
        # Valid but absent lookups, including falsey and structured keys.
        lambda: probe(iter(['A', 'a', 'B']), str.lower, ''),
        lambda: probe([1, 2, 3], int, 0, read=True),
        lambda: probe(['', 'x'], str, None, read=True),
        lambda: probe(range(4), lambda n: (n % 2, n > 0), (2, False)),
        lambda: probe(filter(bool, [0, '']), bool, False, read=True),
        lambda: probe('aabc', str, 'd', validator='abcd'.__contains__),
        lambda: probe(range(6), int, 7, read=True, validator=Validator()),
        missing_after_partial,
        after_drain,
        repeated,
        untouched,
        live_keys,
        # Successful direct access, competing readers, validation and replay.
        lambda: probe([1, -1, 2, -2], abs, 2, read=True),
        lambda: probe([None, None, 1], lambda x: x, None),
        lambda: probe('aabbc', str, 'c'),
        lambda: probe(range(6), int, 2, read=True, validator=Validator()),
        lambda: probe([[], [1], []], len, 0, read=True),
        lambda: probe([('a', 1), ('b', 2)], lambda x: x, ('b', 2)),
        interleaved,
        lazy,
        invalid,
        only_direct,
        equal_keys,
        partition,
    )


def _ichunked(m):
    def sample(data, n):
        # Always cap both levels. Even an endless run of empty chunks (or a
        # chunk that never ends) must be observable without draining it.
        bound = 2 if n <= 0 else 8
        return [_take(c, bound) for c in islice(m.ichunked(data, n), bound)]

    def observed(data, n):
        source = _Logged(data)
        result = _outcome(lambda: sample(source, n))
        return result, source.events

    def started(n):
        source = iter(range(5))
        next(source)
        result = _outcome(lambda: sample(source, n))
        return result, _take(source)

    def bad_source():
        raise LookupError('pulled a record')
        yield

    def lazy():
        source = _Logged('abcdef')
        chunks = m.ichunked(source, 4)
        before = list(source.events)
        first = next(chunks)
        opened = list(source.events)
        return before, opened, _take(first, 2), source.events

    def interleaved():
        source = _Logged(range(8))
        chunks = m.ichunked(source, 3)
        first = next(chunks)
        second = next(chunks)
        head = _take(second, 2)
        third = next(chunks)
        pulls = list(source.events)
        return head, pulls, _take(third), _take(first), _take(second), source.events

    def cached():
        chunks = _take(m.ichunked(iter('abcdefghij'), 2), 6)
        return [_take(chunks[k], 3) for k in (2, 0, 4, 3, 1, 2)]

    def resume():
        # Opening a later chunk caches just the unread tail of the first.
        source = _Logged(range(9))
        chunks = m.ichunked(source, 4)
        first = next(chunks)
        head = _take(first, 2)
        second = next(chunks)
        return head, _take(first), list(source.events), next(second), source.events

    def delayed_failure():
        stream = m.ichunked(map(int, ['1', 'bad', '3']), 2)
        first = next(stream)
        return next(first), _outcome(lambda: next(first))

    def abandoned():
        # Skip an unread chunk, forcing its source error on outer advancement.
        stream = m.ichunked(map(int, ['1', 'bad', '3']), 2)
        next(stream)
        return next(stream, None) is None

    return (
        # Distinguish opening, reading, invalid size and untouched remainder.
        lambda: observed([None, 2], 0),
        lambda: observed((), 0),
        lambda: observed(['a'], -13),
        lambda: observed((), -42),
        lambda: sample(bad_source(), 0),
        lambda: sample(bad_source(), -3),
        lambda: started(0),
        lambda: started(-2),
        lambda: sample(map(int, ['invalid']), 0),
        lambda: sample(range(1), -(10**30)),
        lambda: sample(m.split_after('xy', str.isalpha), 0),
        lambda: sample(m.value_chain([], [False]), -5),
        # Bound positive sizes too. Test exact, short and compositional inputs
        # alongside lazy reads, deferred errors and out-of-order consumption.
        lambda: observed((), 4),
        lambda: observed('abc', 1),
        lambda: observed(range(2), 5),
        lambda: sample(m.value_chain(1, [2, 3], 'ab'), 2),
        lambda: sample(m.zip_broadcast('k', range(5)), 2),
        lambda: sample(iter([[], [1], [2], [], [3]]), 3),
        lazy,
        interleaved,
        cached,
        resume,
        delayed_failure,
        abandoned,
    )


_CHECKS = {
    'i_value_chain': _value_chain,
    'i_split': _split,
    'i_seekable': _seekable,
    'i_zip_broadcast': _zip_broadcast,
    'i_bucket': _bucket,
    'i_ichunked': _ichunked,
}


def observe(key, source_text):
    """Return 24 deterministic result or exception strings for one trusted module."""
    checks = _CHECKS[key]
    with iterables._loaded(source_text) as module:
        return [_outcome(check) for check in checks(module)]
