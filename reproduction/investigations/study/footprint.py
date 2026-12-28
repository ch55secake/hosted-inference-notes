"""Sensitivity to one-sided insertion sites. Accept either available neighbor."""

from difflib import SequenceMatcher
from typing import NamedTuple


class Footprint(NamedTuple):
    removed: frozenset
    inserts: tuple

    def both(self):
        return self.removed.union(*self.inserts)

    def fits(self, seen):
        return (
            bool(self.removed or self.inserts)
            and self.removed <= seen
            and all(g & seen for g in self.inserts)
        )


def from_files(before, after):
    if before.keys() != after.keys():
        raise ValueError("unsupported change to file set")
    deleted = set()
    insertions = []
    for p, body in before.items():
        if body == after[p]:
            continue
        a, b = body.decode("utf-8").splitlines(True), after[p].decode("utf-8").splitlines(True)
        for kind, i, j, m, n in SequenceMatcher(None, a, b).get_opcodes():
            if kind in ("delete", "replace"):
                deleted.update((p, t) for t in range(i + 1, j + 1))
            elif kind == "insert":
                neighbors = frozenset((p, t) for t in (i, i + 1) if 1 <= t <= len(a))
                if not neighbors:
                    raise ValueError("no original anchor")
                insertions.append(neighbors)
    return Footprint(frozenset(deleted), tuple(insertions))
