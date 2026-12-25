"""Offline request planner and finite-worker replay. No model access.

Prices are in microdollars until the final report. Sol and Astra have the same
price ratios (all Sol prices are 1/4 of Astra); this file uses Sol.
"""
from collections import Counter
from dataclasses import dataclass
from heapq import heappush, heappop
from math import ceil, sqrt
from typing import NamedTuple

U, W, R, O = 2, 2.5, .1, 10
H = 2048


@dataclass(frozen=True)
class Env:
    slots: int = 8
    miss: float = .05
    retry: float = .01
    warm_retry: float = .02
    warm: float = 1.5
    extra: float = 128  # per additional answer beyond the first
    tpm: int = 1000000
    chain: bool = True
    barrier: bool = False
    padding: bool = False
    jitter: float = 0
    nominal: float = 512  # forecast per assignment, NOT a measured length
    sec: float = 1 / 64


class Task(NamedTuple):
    dep: int          # prewarm index, -1 for ready
    read: int         # beyond the already-warm header
    write: int
    fresh: int
    jobs: tuple       # empty == prewarm
    anchor: int       # couples risk draws (smallest job index)


def weights(diff):
    # Purely mechanical, no access to outcomes.
    return [sqrt(min(8192, d + 64)) for d in diff]


class Work:
    def __init__(self, row):
        self.size = row["sizes"]
        if "pr" in row:
            self.key = row["pr"]
            self.diff = row["diffs"]
            self.limit = 128
            self.cap = 256000
            self.needs = [{j for j in [i] + row["near"][i] if self.size[j]}
                          for i in range(len(self.diff))]
        else:
            self.key = "change:" + str(row["index"])
            self.limit = 16
            self.cap = 65536
            self.diff, self.needs = [], []
            for _, d, own, near in row["jobs"]:
                files, left = set(), 32768
                for f in [own] + near[:4]:
                    if f is not None and self.size[f] <= left:
                        files.add(f)
                        left -= self.size[f]
                self.needs.append(files)
                self.diff.append(d)
        self.n = len(self.diff)
        self.ids = range(self.n)
        w = weights(self.diff)
        self.load = [x * self.n / sum(w) for x in w]
        self.order = sorted(self.ids, key=lambda i: -self.load[i])
        self.lens = [self.tokens(s) for s in self.needs]

    def tokens(self, files):
        return sum(self.size[f] for f in files)

    def path(self, width):
        """Same seed and fill rule as the previous experiment."""
        todo = set(self.ids)
        while todo:
            files, group, used = set(), [], 0
            for _ in range(width):
                if not todo:
                    break
                if not group:
                    j, best = min(todo), 0
                else:
                    best = -1
                    for i in sorted(todo):
                        saved = self.tokens(files & self.needs[i])
                        if saved > best and used + self.lens[i] - saved <= self.cap:
                            j, best = i, saved
                    if best == -1:
                        break
                used += self.lens[j] - best
                files |= self.needs[j]
                group.append(j)
                todo.remove(j)
            yield group

    def pair(self, width):
        """Largest overlap first, without filling with unrelated assignments."""
        groups = {i: [i] for i in self.ids}
        need = dict(enumerate(self.needs))
        heap = []

        def offer(i, j):
            if len(groups[i]) + len(groups[j]) > width or need[i].isdisjoint(need[j]):
                return
            if self.tokens(need[i] | need[j]) <= self.cap:
                heappush(heap, (-self.tokens(need[i] & need[j]), i, j))

        for j in self.ids:
            for i in range(j):
                offer(i, j)
        k = self.n
        while heap:
            _, i, j = heappop(heap)
            if i not in groups or j not in groups:
                continue
            need[k] = need[i] | need[j]
            groups[k] = groups.pop(i) + groups.pop(j)
            for b in groups:
                if b != k:
                    offer(b, k)
            k += 1
        return groups.values()

    def bins(self, k, affinity):
        """LPT or overlap-first packing under a predicted decode ceiling."""
        groups, totals = [[] for _ in range(k)], [0.] * k
        files, used = [set() for _ in range(k)], [0] * k
        bound = max(max(self.load), self.n / k) * affinity
        for j in self.order:
            options = []
            for i in range(len(groups)):
                if len(groups[i]) >= self.limit:
                    continue
                saved = self.tokens(files[i] & self.needs[j])
                if used[i] + self.lens[j] - saved > self.cap:
                    continue
                overflow = max(0, totals[i] + self.load[j] - bound)
                options.append((overflow, -saved, totals[i], i))
            if options:
                _, neg, _, i = min(options)
            else:
                neg, i = 0, len(groups)
                groups.append([])
                totals.append(0)
                files.append(set())
                used.append(0)
            groups[i].append(j)
            totals[i] += self.load[j]
            files[i] |= self.needs[j]
            used[i] += self.lens[j] + neg
        return [g for g in groups if g]

    def partitions(self):
        seen = {}

        def add(family, groups):
            key = tuple(sorted(tuple(sorted(g)) for g in groups))
            if key not in seen:
                assert sorted(i for group in key for i in group) == list(self.ids)
                seen[key] = set()
            seen[key].add(family)

        for width in [1, 2, 4, 8, 16]:
            add("path", self.path(width))
            if width > 1:
                add("pair", self.pair(width))
        # Both controls and Canopy may use a single response if it fits.
        if self.limit > 16:
            add("path", self.path(self.limit))
            add("pair", self.pair(self.limit))
        for width in [3, 5, 6, 7, 10, 12, 14, 24, 32, 48, 64]:
            if width <= min(self.limit, self.n):
                add("simple", self.path(width))
        ks = set(range(1, min(self.n, 10) + 1))
        ks |= {ceil(self.n / w) for w in [2, 3, 4, 6, 8, 12, 16]}
        for k in sorted(ks):
            if k >= self.n or k < ceil(self.n / self.limit):
                continue
            add("simple", self.bins(k, 0))
            add("search", self.bins(k, 1))
            add("search", self.bins(k, 1.3))
        return seen

    def tree(self, need, weighted):
        # Greedy laminar prefix order: max readers or max redundant tokens.
        nodes = []

        def split(group, done, depth):
            while len(group) > 1 and depth < 3:
                freq = Counter(f for i in group for f in need[i] - done)
                if not freq:
                    break
                f = max(freq, key=lambda x: ((freq[x] - 1) * (self.size[x] if weighted else 1), -x))
                if freq[f] < 2:
                    break
                active = {i for i in group if f in need[i]}
                shared = set.intersection(*(need[i] for i in active)) - done
                if (len(active) * (U - R) - W) * self.tokens(shared) > R * (H + self.tokens(done)):
                    nodes.append((active, self.tokens(shared)))
                    split(active, done | shared, depth + 1)
                group = group - active

        split(set(range(len(need))), set(), 0)
        return nodes

    def graph(self, groups, source, nodes, chain):
        # Each cache node has exactly one parent. Co-write the first selected
        # child with its parent, even on a branching path: separate breakpoints
        # in the same call. The other children read only the parent prefix.
        last, covered, owner = [-1] * len(groups), [0] * len(groups), []
        warms, depths = [], [0] * len(groups)
        tail = {}
        for idx, (members, added) in enumerate(nodes):
            i = min(members)
            parent, read = last[i], covered[i]
            assert all(last[j] == parent and covered[j] == read for j in members)
            p = owner[parent] if parent >= 0 else -1
            if chain and p != -1 and tail[p] == parent:
                slot = p
                warms[p] = warms[p]._replace(write=warms[p].write + added)
            else:
                slot = len(warms)
                warms.append(Task(p, read, added, 0, (), groups[i][0]))
            tail[slot] = idx
            owner.append(slot)
            for j in members:
                last[j] = idx
                covered[j] += added
                depths[j] += 1
        out = list(warms)
        for i, g in enumerate(groups):
            assert depths[i] <= 3 and covered[i] <= source[i] <= self.cap and len(g) <= self.limit
            private = source[i] - covered[i] + sum(self.diff[j] + 128 for j in g)
            assert H + private + covered[i] <= 272000
            out.append(Task(owner[last[i]] if last[i] >= 0 else -1, covered[i], 0, private, g, g[0]))
        assert sum(t.write + t.fresh for t in out) <= sum(source) + sum(self.diff) + 128 * self.n
        return tuple(out)

    def plans(self, chain=True, padding=False):
        out = {}
        base = tuple(sorted(tuple(sorted(g)) for g in self.path(self.limit)))
        for groups, families in self.partitions().items():
            need = [set.union(*(self.needs[j] for j in group)) for group in groups]
            source = [self.tokens(row) for row in need]
            plain = self.graph(groups, source, [], chain)
            out[plain] = families | ({"fixed"} if groups == base else set())
            for weighted in (True, False):
                nodes = self.tree(need, weighted)
                if nodes:
                    out.setdefault(self.graph(groups, source, nodes, chain), set()).update(families)
            # Single superset: only include source files used by at least two
            # groups. Let the ordinary cost/time selection reject poor cases.
            if padding and len(groups) > 2:
                counts = Counter(f for row in need for f in row)
                hot = {f for f, n in counts.items() if n >= 2}
                expanded = [self.tokens(row | hot) for row in need]
                if hot and max(expanded) <= self.cap:
                    root = [(set(range(len(groups))), self.tokens(hot))]
                    out.setdefault(self.graph(groups, expanded, root, chain), set()).update(families)
        return out


class Choice:
    """Prepared using input metadata, before seeing any generated tokens."""
    def __init__(self, w, graph, env):
        self.g = graph
        self.n = w.n
        self.warms = sum(not t.jobs for t in graph)
        self.calls = len(graph) - self.warms
        self.unasked = 0
        self.children = [[] for _ in graph]
        self.initial = []
        self.price = 0.
        self.priority = [0.] * len(graph)
        self.pre = []
        estimates = []
        for k, t in enumerate(graph):
            if t.dep >= 0:
                assert t.dep < k
                self.children[t.dep].append(k)
            else:
                self.initial.append(k)
            if t.jobs and env.padding:
                expected = w.tokens(set.union(*(w.needs[j] for j in t.jobs)))
                self.unasked += t.read + t.fresh - sum(w.diff[j]+128 for j in t.jobs) - expected
                assert self.unasked >= 0
            retry = env.retry if t.jobs else env.warm_retry
            # Failed attempts consume the full request and the slot through
            # backoff. A failed warm does not populate the cache.
            rate = R + env.miss * (W - R)
            self.price += (1 + retry) * (R * H + t.read * rate + W * t.write + U * t.fresh)
            pre = (1.5 if t.jobs else env.warm) + .05 + (t.fresh + t.write + .1 * (H + t.read)) / 25000
            self.pre.append(pre)
            add = env.extra * (1 - len(t.jobs) / self.n) if t.jobs else 0.
            self.price += (1 + retry) * O * add
            dur = pre + env.miss * .9 * t.read / 25000
            dur += env.sec * (env.nominal * sum(w.load[j] for j in t.jobs) + add)
            estimates.append(dur * (1 + retry) + retry)
        for i in reversed(range(len(graph))):
            self.priority[i] = estimates[i] + max((self.priority[j] for j in self.children[i]), default=0.)
        self.time = self.elapsed(estimates, env)

    def elapsed(self, duration, e, tries=None):
        """Static critical-path priorities; actual finishes release dependants.

        Optional local token bucket, charged on full rendered input (not the
        provider's undisclosed limiter). Never chooses from future finishes.
        """
        ready = []
        running = []
        for k in self.initial:
            heappush(ready, (-self.priority[k], k))
        tokens = float(e.tpm)
        now = prev = 0.
        # Barrier ablation defers leaves until all warmups have completed.
        left = self.warms if e.barrier else 0
        held = []
        while running or ready or held:
            while ready and len(running) < e.slots:
                item = heappop(ready)
                _, k = item
                t = self.g[k]
                if left and t.jobs:
                    held.append(item)
                    continue
                if e.tpm:
                    demand = (H + t.read + t.write + t.fresh) * (tries[k] if tries else 1)
                    assert demand <= e.tpm
                    tokens = min(e.tpm, tokens + (now - prev) * e.tpm / 60)
                    prev = now
                    if tokens + 1e-5 < demand:
                        heappush(ready, item)
                        wait = now + (demand - tokens) * 60 / e.tpm
                        if running and running[0][0] <= wait:
                            break
                        now = wait
                        continue
                    tokens -= demand
                heappush(running, (now + duration[k], k))
            now, k = heappop(running)
            if left:
                left -= 1
                if not left:
                    for item in held:
                        heappush(ready, item)
                    held.clear()
            for j in self.children[k]:
                heappush(ready, (-self.priority[j], j))
        # 0.25s orchestration + 20ms per RPC + 1s final local check.
        return now + 1.25 + .02 * (sum(tries) if tries else len(self.g))

    def run(self, e, lengths, sec, draws):
        durations, tries = [], []
        bill = 0.
        for i, t in enumerate(self.g):
            miss, failure, noise = draws[bool(t.jobs)][t.anchor]
            failed = failure < (e.retry if t.jobs else e.warm_retry)
            missed = t.read if miss < e.miss else 0
            pre = self.pre[i] + .9 * missed / 25000
            tokens = sum(lengths[j] for j in t.jobs)
            if t.jobs:
                tokens += e.extra * (1 - len(t.jobs) / self.n)
            dur = (pre + tokens * sec) * (1 + e.jitter * noise)
            price = R * (H + t.read - missed) + W * (t.write + missed) + U * t.fresh + O * tokens
            bill += (1 + failed) * price
            tries.append(1 + failed)
            durations.append((1 + failed) * dur + failed)
        return self.elapsed(durations, e, tries), bill


def frontier(options):
    """Lower convex envelope for randomized marginal budget allocation."""
    points = []
    for q in sorted(options, key=lambda x: (x.price, x.time)):
        if points and (q.time >= points[-1].time or q.price < points[-1].price + 1e-7):
            continue
        while len(points) >= 2:
            a, b = points[-2:]
            if (a.time-b.time) * (q.price-b.price) > (b.time-q.time) * (b.price-a.price):
                break
            points.pop()
        points.append(q)
    return points


def allocate(rows, budget):
    # Both arms may pool the same dollars across the known queue of PRs.
    # No cost for the conserved assignment outputs is in `budget` or `price`.
    hulls = [frontier(options) for options in rows]
    choices = [[(h[0], 1.)] for h in hulls]
    left = budget - sum(h[0].price for h in hulls)
    assert left > -1e-5, left
    steps = []
    for i, hull in enumerate(hulls):
        for j, (a, b) in enumerate(zip(hull, hull[1:])):
            steps.append(((a.time - b.time) / (b.price - a.price), i, j))
    for slope, i, j in sorted(steps, key=lambda s: (-s[0], s[1], s[2])):
        if left < 1e-7:
            break
        a, b = hulls[i][j:j+2]
        assert choices[i] == [(a, 1.)]
        delta = b.price - a.price
        if delta <= left:
            choices[i] = [(b, 1.)]
            left -= delta
        else:
            p = left / delta
            choices[i] = [(a, 1 - p), (b, p)]
            break
    return choices
