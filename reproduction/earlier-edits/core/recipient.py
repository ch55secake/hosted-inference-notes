"""Measure immediately preceding runs and keep the first observation."""

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Choice:
    supported: bool
    next: bool
    lookup: bool
    edit: bool
    some: bool
    write: bool
    mutation: bool
    calls: int
    output: int
    uncached: int
    prompt: int


def count(seq):
    z = Counter(attempts=1)
    run = []
    for i, q in enumerate(seq):
        z.update(
            n=1,
            out=q.output,
            fresh=q.uncached,
            prompt=q.prompt,
            eligible=q.lookup,
            calls=q.calls,
            supported=q.supported,
        )
        if not i or not seq[i - 1].next:
            run.clear()
        if q.lookup:
            if q.next:
                z["has_next"] += 1
                if run:
                    z.update(suffix=1, suffix_out=q.output, suffix_fresh=q.uncached)
            run.append(q)
            continue
        for name, selected in [
            ("edit", q.edit),
            ("some", q.some),
            ("write", q.write),
            ("mutation", q.mutation),
            ("any", True),
        ]:
            if not selected:
                continue
            z[name] += 1
            if not run:
                continue
            z[name + "_groups"] += 1
            z[name + "_long"] += len(run) > 1
            z[name + "_all"] += len(run)
            z[name + "_all_out"] += sum(x.output for x in run)
            z[name + "_n"] += len(run) - 1
            z[name + "_out"] += sum(x.output for x in run[1:])
            z[name + "_fresh"] += sum(x.uncached for x in run[1:])
            if len(run) > 1:
                z[name + "_duplicate"] += q.output
        run.clear()
    assert z["edit_n"] <= z["some_n"] <= z["any_n"] <= z["suffix"]
    for k in ("edit", "some", "write", "mutation", "any", "suffix"):
        z[k + "_positive"] = int(z[k if k == "suffix" else k + "_n"] > 0)
    return z
