"""Wider opportunities. All classifications are descriptive, never authority to skip a command."""

from collections import Counter, defaultdict

from schedule import suffix


def larger(rows, labels):
    assert len(rows) == len(labels)

    def candidate(i, policy):
        r = rows[i]
        if not r.lookup("any_shell"):
            return False
        if policy == "all":
            return True
        if policy == "inspect":
            return r.lookup("inspect_text")
        if labels[i] == "source":
            return True
        return policy == "unresolved" and labels[i] == "unknown"

    out = defaultdict(Counter)
    scope = out["scope"]
    for r in rows:
        scope.update(r.mass())
    for rule in ("inspect", "syntax", "unresolved", "all", "spaced", "tracked"):
        c = out[rule]
        seen = set()
        for j, row in enumerate(rows):
            if not row.edit:
                continue
            hits = []
            k = j
            while k > 0 and rows[k].adjacent:
                k -= 1
                r = rows[k]
                if r.edit or "patch" in r.kinds:
                    break
                if rule == "tracked" and not (
                    r.same and rows[k + 1].connected and r.timed
                ):
                    break
                if candidate(k, rule):
                    hits.append(k)
                elif rule not in ("spaced", "tracked"):
                    break
            hits.reverse()
            c.update(sequences=bool(hits), long=len(hits) > 1, all_steps=len(hits))
            if not hits:
                continue
            if len(hits) > 1:
                c.update(row.mass("branch_"))
                c.update(
                    net_out=sum(rows[i].generated for i in hits[1:]) - row.generated,
                    profitable=sum(rows[i].generated for i in hits[1:]) > row.generated,
                )
            for i in hits:
                c.update(rows[i].mass("all_"))
            for i in hits[1:]:
                assert i not in seen
                seen.add(i)
                r = rows[i]
                c.update(r.mass())
                if rule == "all":
                    z = out["type_" + labels[i]]
                    z.update(r.mass())
                    if r.foreground:
                        z.update(r.mass("foreground_"))
            if rule in ("inspect", "all"):
                assert hits == list(
                    suffix(
                        rows, j, "inspect_text" if rule == "inspect" else "any_shell"
                    )
                )
        assert len(seen) == c["n"]
    for a, b in (
        ("inspect", "syntax"),
        ("syntax", "unresolved"),
        ("unresolved", "all"),
        ("syntax", "spaced"),
        ("tracked", "spaced"),
    ):
        assert out[a]["n"] <= out[b]["n"]
    assert out["all"]["n"] == sum(
        z["n"] for k, z in out.items() if k.startswith("type_")
    )
    return out
