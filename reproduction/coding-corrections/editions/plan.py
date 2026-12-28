"""Finite schedules for an invoice with two independent inputs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Case:
    start: tuple[int, int]
    edits: tuple[tuple[int, int], ...]
    first: int
    second: int
    release: int | None = None
    trust: bool = True

    def states(self):
        value = [*self.start, 0]
        out = [tuple(value)]
        for index, n in self.edits:
            assert value[index] != n
            value[index] = n
            out.append(tuple(value))
        return out

    def oracle(self):
        v = self.states()
        a, b = self.first, self.second
        release = self.release if self.release is not None else len(self.edits)
        assert 0 <= a <= b <= release <= len(self.edits)
        seen = v[a][0], v[b][1]
        endpoint = v[-1][:2]
        return dict(
            current=seen == endpoint,
            status=int(sum(seen) != 20),
            reference=int(sum(endpoint) != 20),
            transient=all(s[:2] != seen for s in v),
            same=v[0][:2] == endpoint,
            project=not self.edits,
            inputs=all(i == 2 for i, _ in self.edits),
            issued=seen == v[release][:2],
        )


CASES = {
    "pass": Case((19, 1), (), 0, 0),
    "fail": Case((18, 1), (), 0, 0),
    "unrelated": Case((19, 1), ((2, 1),), 0, 0),
    "old_pass": Case((19, 1), ((0, 20),), 0, 0),
    "old_fail": Case((18, 1), ((0, 19),), 0, 0),
    "late_fail": Case((19, 1), ((0, 20),), 1, 1),
    "late_pass": Case((18, 1), ((0, 19),), 1, 1),
    "old_equal": Case((19, 1), ((0, 18), (1, 2)), 0, 0),
    "late_equal": Case((19, 1), ((0, 18), (1, 2)), 2, 2),
    "middle": Case((19, 1), ((0, 18), (0, 19)), 1, 1),
    "restored": Case((19, 1), ((0, 18), (0, 19)), 0, 0),
    "split": Case((19, 2), ((0, 18), (1, 1)), 0, 2),
    "phantom": Case((19, 3), ((0, 18), (1, 1)), 0, 2),
    "delayed": Case((19, 1), ((0, 18),), 0, 0, 0),
    "unknown": Case((19, 1), (), 0, 0, None, False),
}


def plan():
    names = list(CASES)
    for block, items in enumerate((names, names[::-1], names[5:] + names[:5])):
        for name in items:
            yield block, name
