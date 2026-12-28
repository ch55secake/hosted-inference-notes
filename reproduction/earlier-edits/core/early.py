"""Optimistic early checking between creation and dispatch of one patch tool."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from schedule import search


@dataclass(frozen=True, slots=True)
class Argument:
    files: int
    start: int | None
    end: int | None
    changed: int

    def known(self):
        return self.start is not None and self.end is not None


def reduce(rows, metadata):
    assert len(rows) == len(metadata)
    a = defaultdict(Counter)
    for j, r in enumerate(rows):
        m = metadata[j]
        if not r.edit:
            continue
        z = a["scope"]
        z.update(patches=1, single=len(r.kinds) == 1)
        if len(r.kinds) != 1:
            continue
        if m is None:
            z["no_meta"] += 1
            continue
        z.update(
            known_files=1,
            multi=m.files >= 2,
            multi_modified=m.changed >= 2,
            files=m.files,
        )
        if m.files < 2:
            continue
        if m.known():
            assert 0 <= m.start <= m.end <= r.ms
            z.update(known=1, argument=m.end - m.start, positive=int(m.end > m.start))
        pairs = list(search(rows, j))
        for k, stable in pairs:
            for key in (
                ["linked"]
                + (["immediate"] if k == j + 1 else [])
                + (["stable"] if stable else [])
            ):
                c = a[key]
                v = rows[k].window
                c.update(pairs=1, ms=rows[k].ms, tail=v.tail if v else 0)
                if v is None or not m.known():
                    c.update(unknown=1, allowance=rows[k].ms)
                    continue
                gap = sum(t.ms for t in rows[j + 1 : k])
                post = v.earlier(gap)
                ready = v.earlier(r.ms - m.end + gap)
                first = v.earlier(r.ms - m.start + gap)
                assert 0 <= post <= ready <= first <= v.tail
                assert first - ready <= m.end - m.start
                c.update(
                    known=1,
                    post=post,
                    ready=ready,
                    early=first,
                    gain=first - ready,
                    after_gain=first - post,
                    argument=m.end - m.start,
                    positive=first > ready,
                    both_modified=m.changed >= 2,
                )
                if m.changed >= 2:
                    c["modified_gain"] += first - ready
        # Wider sensitivity credits a first later check through any intervening
        # actions, stopping at a non-assistant boundary or another patch attempt.
        for k in range(j + 1, len(rows)):
            q = rows[k]
            if not q.adjacent or "patch" in q.kinds:
                break
            if not q.foreground:
                continue
            c = a["wide"]
            c.update(
                pairs=1,
                tail=q.window.tail if q.window else 0,
                ms=q.ms,
                allowance=q.ms if not q.window or not m.known() else 0,
            )
            if m.known() and q.window:
                gap = sum(t.ms for t in rows[j + 1 : k])
                s = q.window.earlier(r.ms - m.start + gap) - q.window.earlier(
                    r.ms - m.end + gap
                )
                c.update(known=1, gain=s, positive=s > 0)
            break
    for k in ("linked", "immediate", "stable", "wide"):
        _ = a[k]
    return a
