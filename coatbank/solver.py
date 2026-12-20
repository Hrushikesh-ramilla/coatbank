"""Exact min-cost maximum flow. All distances are whole kilometres."""

from dataclasses import dataclass
from heapq import heappop, heappush
from time import perf_counter

S, T = "@", "~"
LOCKED = {"RESERVED", "IN_TRANSIT", "DELIVERED"}
HELD = {"DIVERTED", "RETURNING"}


def km(j, r):
    return abs(j["km"] - r["km"])


def split(d):
    frozen = {k: j["slot"] for k, j in d["j"].items() if j["status"] in LOCKED}
    taken = set(frozen.values())
    if len(taken) != len(frozen) or any(
        r not in d["r"] or d["j"][k]["size"] not in d["r"][r]["fit"]
        for k, r in frozen.items()
    ):
        raise ValueError("Invalid locked destination")
    return (
        {
            k: j
            for k, j in d["j"].items()
            if k not in frozen and j["status"] not in HELD
        },
        {k: r for k, r in d["r"].items() if k not in taken},
        frozen,
    )


def bounds(d):
    coords = [a["km"] for group in ("j", "r") for a in d[group].values()] or [0]
    n, dist = d["bounds"]
    return [max(n, min(len(d["j"]), len(d["r"]))), max(dist, max(coords) - min(coords))]


@dataclass(slots=True)
class Arc:
    v: str
    twin: int
    cost: int
    kind: str
    reverse: bool
    cap: int


class Graph:
    def __init__(self, d, q, prior):
        self.g = {S: [], T: []}
        self.p = {S: 0, T: 0}
        self.searches = 0
        self.q = q
        n, D = d["bounds"]
        self.wd = wd = n + 1 if q else 1
        self.wf = wf = n * (D * wd + q) + 1
        wu = n * (2 * wf + D * wd + q) + 1
        B = n + 1
        prices = {"Critical": 0, "High": wu * B * (B - 1), "Standard": wu * (B * B - 1)}
        js, self.rs, self.locked = split(d)
        for r in sorted(self.rs):
            self.node("r" + r)
            self.edge("r" + r, T, prices[self.rs[r]["priority"]], "demand")
        for k in sorted(js):
            self.add(k, js[k], prior.get(k))
            self.edge(S, "j" + k, 0, "supply")

    def clone(self):
        from copy import copy

        other = copy(self)
        other.p = self.p.copy()
        other.g = {
            u: [Arc(a.v, a.twin, a.cost, a.kind, a.reverse, a.cap) for a in adj]
            for u, adj in self.g.items()
        }
        return other

    def node(self, u):
        self.g[u] = []
        self.p[u] = 0

    def edge(self, u, v, c, kind):
        i, h = len(self.g[u]), len(self.g[v])
        self.g[u].append(Arc(v, h, c, kind, False, 1))
        self.g[v].append(Arc(u, i, -c, kind, True, 0))
        return u, i

    def add(self, k, j, old=None):
        u = "j" + k
        self.node(u)
        for r in sorted(self.rs):
            slot = self.rs[r]
            if j["size"] in slot["fit"]:
                cost = (
                    self.wf * slot["fit"][j["size"]]
                    + self.wd * km(j, slot)
                    + self.q * (r != old)
                )
                self.edge(u, "r" + r, cost, "pair")

    def push(self, u, i):
        a = self.g[u][i]
        if not a.cap:
            raise ValueError("Invalid path")
        a.cap = 0
        self.g[a.v][a.twin].cap = 1

    def search(self, start, limit=None, ignore=None):
        self.searches += 1
        heap = [(0, 0, start)]
        best = {start: (0, 0)}
        done, pred = {}, {}
        while heap:
            d, h, u = heappop(heap)
            if limit is not None and d >= limit:
                break
            if u in done:
                continue
            done[u] = d
            for i, a in enumerate(self.g[u]):
                if not a.cap or (u, a.v) == ignore:
                    continue
                val = (d + a.cost + self.p[u] - self.p[a.v], h + 1)
                if a.v not in best or val < best[a.v]:
                    best[a.v] = val
                    pred[a.v] = u, i
                    heappush(heap, (*val, a.v))
        return done, pred

    def shift(self, d, m):
        for u in self.p:
            self.p[u] += min(d.get(u, m), m)

    def send(self, pred, u, start):
        while u != start:
            u, i = pred[u]
            self.push(u, i)

    def fresh(self):
        while True:
            d, pred = self.search(S)
            if T not in d:
                break
            self.send(pred, T, S)
            self.shift(d, max(d.values()))
        return self.check()

    def insert(self, k, j):
        self.searches = 0
        u = "j" + k
        self.add(k, j)
        p = self.p
        p[u] = max([0] + [p[a.v] - a.cost for a in self.g[u]])
        d, pred = self.search(u)
        m = max(max(d.values()), p[u] - p[S])
        supply = self.edge(S, u, 0, "supply")
        if T in d or (S in d and d[S] - p[u] + p[S] < 0):
            self.push(*supply)
            self.send(pred, T if T in d else S, u)
        self.shift(d, m)
        delta = p[S] - p[u]
        if T in d and delta > 0:
            e, _ = self.search(S, delta, (u, S))
            self.shift(e, delta)
        return self.check()

    def install(self, plan):
        for u, adj in self.g.items():
            for i, a in enumerate(adj):
                if a.kind == "pair" and not a.reverse and plan.get(u[1:]) == a.v[1:]:
                    for x, y in ((S, u), (u, a.v), (a.v, T)):
                        self.push(
                            x, next(h for h, b in enumerate(self.g[x]) if b.v == y)
                        )
        for _ in self.g:
            changed = False
            for u, adj in self.g.items():
                for a in adj:
                    if a.cap and self.p[a.v] > self.p[u] + a.cost:
                        self.p[a.v] = self.p[u] + a.cost
                        changed = True
            if not changed:
                break
        else:
            raise ValueError("Negative cycle")
        if self.check() != plan:
            raise ValueError("Invalid stored plan")
        return self

    def check(self):
        plan = {}
        balance = dict.fromkeys(self.g, 0)
        seen, queue = {S}, [S]
        for u in queue:
            for a in self.g[u]:
                if a.cap and a.v not in seen:
                    seen.add(a.v)
                    queue.append(a.v)
        if T in seen:
            raise ValueError("Remaining path")
        for u, adj in self.g.items():
            for a in adj:
                if a.cap and a.cost + self.p[u] - self.p[a.v] < 0:
                    raise ValueError("Invalid potentials")
                if not a.cap and not a.reverse:
                    balance[u] -= 1
                    balance[a.v] += 1
                    if a.kind == "pair":
                        plan[u[1:]] = a.v[1:]
        if (
            any(balance[u] for u in balance if u not in (S, T))
            or len(plan) != len(set(plan.values()))
            or balance[T] != len(plan)
            or set(plan.values()) & set(self.locked.values())
        ):
            raise ValueError("Invalid flow")
        return plan


def solve(d, prior, addition=None, cache=None):
    start = perf_counter()
    expanded = bounds(d)
    if expanded != d["bounds"]:
        addition = None
        d["bounds"] = expanded
    mode = "fresh"
    if addition:
        try:
            if cache:
                graph = cache.clone()
                mode = "warm"
            else:
                before = dict(d, j={k: j for k, j in d["j"].items() if k != addition})
                graph = Graph(before, 0, {}).install(prior)
                mode = "cold"
            ready = perf_counter()
            result = graph.insert(addition, d["j"][addition])
            searches = graph.searches
            solved = perf_counter()
        except ValueError:
            mode = "fresh"
    if mode == "fresh":
        fresh = Graph(d, 1, prior)
        ready = perf_counter()
        result = fresh.fresh()
        searches = fresh.searches
        solved = perf_counter()
        graph = Graph(d, 0, {}).install(result)
    end = perf_counter()
    for k, j in d["j"].items():
        if k not in graph.locked and j["status"] not in HELD:
            j.update(
                slot=result.get(k), status="PLANNED" if k in result else "AVAILABLE"
            )
    return graph, dict(
        mode=mode,
        searches=searches,
        setup_ms=round(1000 * (ready - start), 3),
        solve_ms=round(1000 * (solved - ready), 3),
        rebuild_ms=round(1000 * (end - solved), 3),
    )
