"""Serialized in-memory counterexample and reference host for synthetic tests.

This store supplies the strong identity, access and freshness contract by
construction. It accepts no system files and executes no external commands.
"""

import json
from dataclasses import dataclass, field
from io import StringIO
from itertools import product

from archive import BOUNDED, LIMIT, WHOLE, predict, shape, source

ARMS = ("literal", "whole", "single", "union")
DENIED = "Access denied."
BAD_RANGE = "Invalid range."


def ordinary(path, text, interval, uppercase=False):
    """Uncached synthetic backend. Reproduce the ordinary numbered wire form."""
    if uppercase:
        text = text.upper()
    stream = StringIO(text, newline=None)
    if interval is None:
        first, body = 1, stream.read()
    else:
        rows = stream.readlines()
        first, end = interval
        end = len(rows) if end == -1 else end
        if not (1 <= first <= end <= len(rows)):
            return BAD_RANGE
        body = "\n".join("".join(rows[first - 1 : end]).splitlines())
    if len(body) > LIMIT:
        body = body[:LIMIT] + "<response clipped>"
    result = (
        "Here's the result of running "
        + chr(96)
        + "cat -n"
        + chr(96)
        + f" on {path}:\n"
    )
    for n, row in enumerate(body.split("\n"), first):
        result += str(n).rjust(6) + "\t" + row + "\n"
    return result


@dataclass(frozen=True, slots=True)
class Stamp:
    uid: str
    object_id: int
    generation: int
    uppercase: bool


class Store:
    """Private, trusted store. Operations happen serially between requests."""

    def __init__(self):
        self.bindings = {}
        self.raw = {}
        self.generations = {}
        self.permitted = set()
        self.reads = 0
        self.checks = 0

    def bind_new(self, path, data):
        n = len(self.raw)
        self.bindings[path] = n
        self.raw[n] = data
        self.generations[n] = 0

    def alias(self, dest, src):
        self.bindings[dest] = self.bindings[src]

    def write(self, path, data):
        n = self.bindings[path]
        self.generations[n] += 1
        self.raw[n] = data

    def authorize(self, uid, path, uppercase):
        self.checks += 1
        if (uid, path) not in self.permitted or path not in self.bindings:
            return None
        n = self.bindings[path]
        return Stamp(uid, n, self.generations[n], uppercase)

    def backend(self, stamp, path, interval):
        self.reads += 1
        return ordinary(path, self.raw[stamp.object_id], interval, stamp.uppercase)


@dataclass
class Saved:
    stamp: Stamp
    rows: dict = field(default_factory=dict)
    intervals: list = field(default_factory=list)

    def eligible(self, policy, a, b):
        if policy == "union":
            return True
        for lo, hi, kind in self.intervals:
            if kind == BOUNDED and (lo, hi) == (a, b):
                return True
            if policy == "whole" and kind == WHOLE:
                return True
            if policy == "single" and lo <= a and hi >= b:
                return True
        return False


class Host:
    def __init__(self, store, policy="union"):
        if policy not in ARMS:
            raise ValueError("unknown policy")
        self.store, self.policy = store, policy
        self.cache = {}

    def view(self, uid, path, interval=None, uppercase=False):
        stamp = self.store.authorize(uid, path, uppercase)
        if stamp is None:
            self.cache.pop(path, None)
            return DENIED, False
        req = shape({"view_range": list(interval)} if interval is not None else {})
        kind, a, b = req
        state = self.cache.get(path)
        if state is None or stamp != state.stamp:
            state = self.cache[path] = Saved(stamp)
        if kind == BOUNDED and state.eligible(self.policy, a, b):
            answer = predict(state.rows, path, a, b)
            if answer is not None:
                state.intervals.append((a, b, kind))
                return answer, True
        answer = self.store.backend(stamp, path, interval)
        src = source(path, req, answer)
        if src is None:
            self.cache.pop(path, None)
        else:
            state.rows.update(enumerate(src.rows, src.lo))
            state.intervals.append((src.lo, src.hi, src.kind))
        return answer, False


def texts():
    """Exactly 3 real lines, each blank, ASCII or a non-ASCII row with a tab."""
    for rows in product(("", "x", "β\t"), repeat=3):
        value = "\n".join(rows)
        yield value + "\n"
        if rows[-1]:
            yield value


def sequences(arm):
    store = Store()
    store.permitted.add(("a", "f"))
    finite = [(i, j) for i in range(1, 4) for j in range(i, 4)]
    all_views = [None, (1, -1), (2, -1), (3, -1)] + finite
    cases = hits = 0
    for text in texts():
        store.bind_new("f", text)
        baseline = {q: ordinary("f", text, q) for q in all_views}
        for seq in product(all_views, all_views, finite):
            host = Host(store, arm)
            cases += 1
            for q in seq:
                output, hit = host.view("a", "f", q)
                assert output.encode() == baseline[q].encode()
                hits += hit
    assert cases == 27000 and cases * 3 == store.checks == hits + store.reads
    return {
        "sequences": cases,
        "checks": store.checks,
        "reads": store.reads,
        "hits": hits,
    }


def transitions(arm):
    cases = calls = hits = reads = denials = 0
    for left, right in product(texts(), repeat=2):
        store = Store()
        store.permitted = {("a", "f"), ("b", "f")}
        host = Host(store, arm)
        cases += 1

        def query(
            text, interval=(1, 3), uid="a", upper=False, must_miss=True, host=host
        ):
            nonlocal calls, hits, denials
            calls += 1
            result, reused = host.view(uid, "f", interval, upper)
            if text is None:
                denials += 1
                expected = DENIED
            else:
                expected = ordinary("f", text, interval, upper)
            assert result.encode() == expected.encode()
            assert not (reused and must_miss)
            hits += reused

        store.bind_new("f", left)
        query(left)
        query(left, must_miss=False)
        store.bind_new("f", right)  # different object at generation zero
        query(right)
        store.alias("alias", "f")
        store.write("alias", left)  # unseen write through another path
        query(left)
        store.write("alias", right)
        query(right)
        query(right, uid="b")
        query(right, uid="b", upper=True)
        query(right, (2, 3), uid="b", upper=True, must_miss=False)
        store.permitted.remove(("b", "f"))
        query(None, uid="b", upper=True)
        store.permitted.add(("b", "f"))
        query(right, uid="b", upper=True)
        query(right, (1, 4), uid="b", upper=True)
        query(right, uid="b", upper=True)
        assert store.checks == 12
        reads += store.reads
    assert calls == hits + reads + denials and cases == 2025
    return {
        "sequences": cases,
        "checks": calls,
        "reads": reads,
        "hits": hits,
        "denied": denials,
    }


def experiment():
    return {arm: {"fixed": sequences(arm), "changes": transitions(arm)} for arm in ARMS}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled")
    print(json.dumps(experiment(), indent=2, sort_keys=True))
