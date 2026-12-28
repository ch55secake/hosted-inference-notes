"""Timing opportunity for earlier edits and isolated verification.

All times are integer offsets in one unit. Removing a source decision includes
its recorded client duration. Never credit an intervening inter-message gap.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Run:
    begin: int
    end: int
    movable: bool


@dataclass(frozen=True, slots=True)
class Window:
    stream: int
    end: int
    runs: tuple[Run, ...]

    def __post_init__(self):
        if not (
            0 <= self.stream <= self.end
            and self.runs
            and any(r.movable for r in self.runs)
            and all(
                0 <= r.begin <= min(self.stream, r.end) and r.end <= self.end
                for r in self.runs
            )
        ):
            raise ValueError("incomplete or unordered tool clock")

    @property
    def critical(self):
        return max(self.stream, max(r.end for r in self.runs))

    @property
    def floor(self):
        return max([self.stream] + [r.end for r in self.runs if not r.movable])

    @property
    def longest(self):
        return max(r.end - r.begin for r in self.runs if r.movable)

    @property
    def tail(self):
        return self.critical - self.floor

    def earlier(self, lead):
        """Duration saved if selected requests may start lead before the decision."""
        if lead < 0:
            raise ValueError("negative lead")
        return min(self.tail, self.critical - self.longest + lead)


EMPTY = Window(0, 0, (Run(0, 0, True),))


def joint(window, h, p, w, x, d):
    """h suffix, p edit, w retained bridge, x deleted suffix, d candidate delay."""
    if not (0 <= x <= h and min(p, w, d) >= 0 and d <= h - x + p + w):
        raise ValueError("invalid schedule")
    return x + window.earlier(h - x + p + w - d)


def opportunity(window, h, p, w):
    at_call = window.earlier(0)
    post = joint(window, h, p, w, 0, h + p)
    concurrent = joint(window, h, p, w, 0, p)
    instant = joint(window, h, p, w, 0, 0)
    advance = joint(window, h, p, w, h, p)
    fast = joint(window, h, p, w, h, 0)
    assert advance == h + post and fast == h + window.earlier(p + w)
    assert 0 <= at_call <= post <= concurrent <= instant <= fast <= h + window.tail
    assert concurrent <= advance <= fast
    return Counter(
        tail=window.tail,
        at_call=at_call,
        post=post,
        concurrent=concurrent,
        instant=instant,
        advance=advance,
        fast=fast,
        double_count=concurrent - post,
        extra_instant=fast - advance,
    )


NATIVE = frozenset(("read", "grep", "glob"))
INSPECT = NATIVE.union(("observe", "review"))
POLICIES = ("native", "native_text", "inspect", "inspect_text", "any_shell")


@dataclass(frozen=True, slots=True)
class Step:
    adjacent: bool
    success: bool
    silent: bool
    kinds: tuple[str, ...]
    narrow: tuple[str, ...]
    ms: int
    generated: int
    fresh: int
    timed: bool
    same: bool
    connected: bool
    foreground: int
    window: Window | None

    @property
    def edit(self):
        return (
            self.success and bool(self.kinds) and all(k == "patch" for k in self.kinds)
        )

    def lookup(self, rule):
        if not (self.success and self.kinds):
            return False
        if rule == "any_shell":
            return set(self.kinds) <= NATIVE | {"shell"}
        if rule not in POLICIES:
            raise ValueError(rule)
        if not (self.silent or rule.endswith("_text")):
            return False
        return (
            set(self.kinds) <= NATIVE
            if rule.startswith("native")
            else set(self.narrow) <= INSPECT
        )

    def mass(self, prefix=""):
        return {
            prefix + "n": 1,
            prefix + "ms": self.ms,
            prefix + "out": self.generated,
            prefix + "in": self.fresh,
            prefix + "missing": int(not self.timed),
        }


def starts(rows):
    k = 0
    for j, r in enumerate(rows):
        if j and not r.adjacent:
            yield k, j
            k = j
    if rows:
        yield k, len(rows)


def suffix(rows, j, rule):
    """Half-open interval of source decisions immediately preceding step j."""
    i = j
    while i and rows[i].adjacent and rows[i - 1].lookup(rule):
        i -= 1
    return range(i, j)


def search(rows, j):
    """First completed foreground check following edit j, through stable reads only.

    Return also the immediate successor if it contains foreground checks even
    when unstable. Mixed verification decisions keep all their companions.
    """
    for k in range(j + 1, len(rows)):
        r = rows[k]
        if not r.adjacent:
            break
        observed = r.same and r.connected and r.success
        if r.foreground:
            yield k, observed
            break
        if not (observed and (r.lookup("inspect_text") or not r.kinds)):
            break


def tally(rows):
    a = defaultdict(Counter)
    general = a["scope"]
    general["sessions"] = 1
    general["patch_sessions"] = int(any(s.edit for s in rows))
    checks = a["all_checks"]
    claimed = set()
    for i, j in starts(rows):
        changes = sum(r.edit for r in rows[i:j])
        general.update(stretches=1, changed_stretches=bool(changes))
        if changes:
            for r in rows[i:j]:
                a["changed"].update(r.mass())
    for i, r in enumerate(rows):
        general.update(r.mass())
        general.update(
            patches=r.edit,
            patch_attempts="patch" in r.kinds,
            prose_patches=r.edit and not r.silent,
            check_decisions=bool(r.foreground),
            foreground=r.foreground,
        )
        if r.foreground:
            checks.update(r.mass())
            if r.window is not None:
                v = r.window
                checks.update(
                    known=1,
                    tail=v.tail,
                    at_call=v.earlier(0),
                    positive=v.tail > 0,
                    known_ms=r.ms,
                )
                checks["max_tail"] = max(checks["max_tail"], v.tail)
            else:
                checks.update(unknown=1, allowance=r.ms)
        if not r.edit:
            continue
        links = list(search(rows, i))
        assert len(links) <= 1
        if links:
            k, stable = links[0]
            assert i < k and k not in claimed
            claimed.add(k)
            dst = rows[k]
            bridge = sum(t.ms for t in rows[i + 1 : k])
            v = dst.window or EMPTY
            labels = ["linked"]
            if k == i + 1:
                labels.append("immediate")
            if stable:
                labels.append("stable")
                if k == i + 1:
                    labels.append("stable_immediate")
            for key in labels:
                c = a[key]
                c.update(
                    windows=1,
                    foreground=dst.foreground,
                    known=int(bool(dst.window)),
                    unknown_ms=dst.ms if not dst.window else 0,
                    positive=int(v.tail > 0),
                    bridge=bridge,
                    patch_ms=r.ms,
                    checks_ms=dst.ms,
                )
                c.update(opportunity(v, 0, r.ms, bridge))
                c["max_tail"] = max(c["max_tail"], v.tail)
        else:
            v = EMPTY
            bridge = 0
            stable = False
        for rule in POLICIES:
            inds = suffix(rows, i, rule)
            h = sum(rows[j].ms for j in inds[1:])
            c = a[rule]
            c.update(
                sequences=bool(inds),
                long=len(inds) > 1,
                all_steps=len(inds),
                stable=stable and bool(inds),
                stable_long=stable and len(inds) > 1,
            )
            for j in inds:
                c.update(rows[j].mass("all_"))
            if len(inds) > 1:
                c.update(r.mass("branch_"))
                c.update(solo_branch_ms=min(h, r.ms))
            for j in inds[1:]:
                c.update(rows[j].mass())
                if rule != "any_shell":
                    assert not rows[j].foreground
                if rows[j].foreground:
                    c["overlap_tail"] += rows[j].window.tail if rows[j].window else 0
                    c["overlap_unknown"] += rows[j].ms if not rows[j].window else 0
            # Unavailable checks receive zero credit. Stable links include patches
            # with no lookups so post-edit comparisons share the same denominator.
            v0 = v if stable else EMPTY
            c.update(opportunity(v0, h, r.ms, bridge))
            if len(inds) > 1:
                x = opportunity(v0, h, r.ms, bridge)
                c.update(
                    early_tail=v0.tail,
                    early_post=x["post"],
                    early_advance=x["advance"],
                    early_fast=x["fast"],
                    positive_double=x["double_count"] > 0,
                )
            if not r.silent:
                c.update(
                    prose_long=len(inds) > 1, prose_n=max(0, len(inds) - 1), prose_ms=h
                )
    for rule in POLICIES:
        z = a[rule]
        assert z["advance"] == z["ms"] + a["stable"]["post"]
        assert z["tail"] == a["stable"]["tail"]
        assert z["fast"] <= z["ms"] + checks["tail"]
        assert z["concurrent"] <= z["advance"]
        z["loose"] = z["ms"] + checks["tail"] - z["overlap_tail"]
        z["loose_allowance"] = z["loose"] + checks["allowance"] - z["overlap_unknown"]
        assert z["loose_allowance"] <= general["ms"]
    for rule in ("immediate", "stable_immediate", "linked", "changed"):
        _ = a[rule]
    assert (
        a["stable_immediate"]["windows"]
        <= a["immediate"]["windows"]
        <= a["linked"]["windows"]
    )
    return a


def merge(series):
    totals = defaultdict(Counter)
    by_proj = defaultdict(lambda: defaultdict(Counter))
    for project, v in series:
        for k, z in v.items():
            totals[k].update(z)
            by_proj[project][k].update(z)
    totals["scope"]["projects"] = len(by_proj)
    for k, d in totals.items():
        if "max_tail" in d:
            d["max_tail"] = max(v[k]["max_tail"] for _, v in series)
    for key in POLICIES + ("stable", "all_checks"):
        z = totals[key]
        n = "n" if key in POLICIES else "tail"
        z["positive_sessions"] = sum(bool(v[key][n]) for _, v in series)
        z["positive_projects"] = sum(bool(b[key][n]) for b in by_proj.values())
        z["max_session"] = max((v[key][n] for _, v in series), default=0)
        z["max_project"] = max((v[key][n] for v in by_proj.values()), default=0)
        costs = (
            ("ms", "out", "in", "n", "advance", "fast", "loose_allowance")
            if key in POLICIES
            else ("tail", "post", "at_call")
        )
        for cost in costs:
            den = cost if cost in ("out", "in", "n") else "ms"
            d = totals["scope"][den]
            scores = [
                (z[cost] - v[key][cost]) / (d - v["scope"][den])
                for v in by_proj.values()
                if v["scope"][den] < d
            ]
            if len(scores) > 1:
                z.update(
                    {
                        f"{cost}_min_ppm": round(1e6 * min(scores)),
                        f"{cost}_max_ppm": round(1e6 * max(scores)),
                    }
                )
        if key in POLICIES:
            assert z["n"] == z["all_steps"] - z["sequences"]
            assert z["advance"] == z["ms"] + totals["stable"]["post"]
            assert z["double_count"] == z["concurrent"] - z["post"]
    return totals
