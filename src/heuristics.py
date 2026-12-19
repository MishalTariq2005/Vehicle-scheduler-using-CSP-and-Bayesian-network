"""Part B heuristics: our 'MST + nearest stop + fuel dead-end' heuristic and two baselines.

All heuristics return a lower bound on the remaining TERRAIN cost from state (pos, done, fuel).
"""
import heapq
from collections import deque

INF = float("inf")


def cost_to(world, target):
    """True cheapest terrain cost from EVERY cell to target, respecting one-way streets.
    Dijkstra run backwards from the target over reversed edges (u->v costs cost[v]).
    Why backwards: one Dijkstra gives cost-to-target for all cells at once; why reversed edges:
    one-way streets make cost(u->t) differ from cost(t->u)."""
    rev = {}
    for r in range(world.n):
        for c in range(world.n):
            if world.grid[r][c] >= 0:
                for v, _ in world.moves((r, c)):
                    rev.setdefault(v, []).append((r, c))
    dist, pq = {target: 0}, [(0, target)]
    while pq:
        d, v = heapq.heappop(pq)
        if d > dist[v]:
            continue
        step = world.cost[v[0]][v[1]]                  # entering v costs cost[v]
        for u in rev.get(v, []):
            if d + step < dist.get(u, INF):
                dist[u] = d + step
                heapq.heappush(pq, (d + step, u))
    return dist


def steps_to_any(world, targets):
    """Fewest MOVES from every cell to the nearest of several targets (multi-source reverse BFS).
    Used by the fuel check: fuel burn depends on moves, not on terrain cost."""
    rev = {}
    for r in range(world.n):
        for c in range(world.n):
            if world.grid[r][c] >= 0:
                for v, _ in world.moves((r, c)):
                    rev.setdefault(v, []).append((r, c))
    dist, q = {t: 0 for t in targets}, deque(targets)
    while q:
        v = q.popleft()
        for u in rev.get(v, []):
            if u not in dist:
                dist[u] = dist[v] + 1
                q.append(u)
    return dist


class Heuristics:
    """Precomputes everything once per problem, then each h(s) is a few dictionary lookups.
    Why precompute: h is called for every generated node (hundreds of thousands of times)."""

    def __init__(self, problem):
        self.p = problem
        w = problem.w
        self.min_cost = w.min_cost
        self.D = [cost_to(w, s) for s in problem.stops]                  # D[i][cell] = true cost cell -> stop i
        k = len(problem.stops)
        # undirected edge weight for the MST: cheaper of the two directions (one-way makes them differ)
        self.edge = [[min(self.D[j].get(problem.stops[i], INF), self.D[i].get(problem.stops[j], INF))
                      for j in range(k)] for i in range(k)]
        self._mst_cache = {}
        # fuel check tables: moves to the nearest station, and to each stop
        self.steps_station = steps_to_any(w, list(w.stations)) if w.stations else {}
        self.steps_stop = [steps_to_any(w, [s]) for s in problem.stops]

    def mst(self, left):
        """Weight of a minimum spanning tree over the undelivered stops (Prim's algorithm).
        Cached per set: there are only 2^5 = 32 possible sets, so each MST is computed once."""
        if left in self._mst_cache:
            return self._mst_cache[left]
        nodes = list(left)
        total = 0
        if nodes:
            in_tree, best = {nodes[0]}, {j: self.edge[nodes[0]][j] for j in nodes[1:]}
            while best:
                j = min(best, key=best.get)
                total += best.pop(j)
                in_tree.add(j)
                for k in best:
                    best[k] = min(best[k], self.edge[j][k])
        self._mst_cache[left] = total
        return total

    def fuel_dead(self, s):
        """True if the state can provably never finish: the agent cannot even reach the nearest
        charging station OR undelivered stop with its fuel. Until it reaches one of those, the
        parcel count (and so the Heavy-Cargo burn rate) cannot change, so moves*burn is exact."""
        pos, done, fuel = s
        burn = self.p.w.burn(len(self.p.stops) - len(done))
        if burn == 0 or done == self.p.all_done:        # a goal state is never dead, even in a one-way dead end
            return False
        m = self.steps_station.get(pos, INF)
        for i in range(len(self.p.stops)):
            if i not in done:
                m = min(m, self.steps_stop[i].get(pos, INF))
        return fuel < m * burn

    def ours(self, s):
        """OUR heuristic: cheapest true cost to the nearest undelivered stop + MST over the
        undelivered stops (true one-way-aware costs), or inf if the fuel check proves a dead end."""
        if self.fuel_dead(s):
            return INF
        return self.ours_no_fuel(s)

    def ours_no_fuel(self, s):
        """Ablation: our heuristic WITHOUT the Heavy-Cargo-aware fuel dead-end check."""
        pos, done, _ = s
        left = self.p.all_done - done
        if not left:
            return 0
        return min(self.D[i].get(pos, INF) for i in left) + self.mst(left)

    def nearest_only(self, s):
        """Ablation: our heuristic WITHOUT the MST term (true cost to the nearest stop + fuel check)."""
        if self.fuel_dead(s):
            return INF
        pos, done, _ = s
        left = self.p.all_done - done
        return min(self.D[i].get(pos, INF) for i in left) if left else 0

    def manhattan(self, s):
        """Baseline 1: Manhattan distance to the NEAREST undelivered stop x cheapest terrain cost."""
        (r, c), done, _ = s
        left = self.p.all_done - done
        if not left:
            return 0
        return self.min_cost * min(abs(r - self.p.stops[i][0]) + abs(c - self.p.stops[i][1]) for i in left)

    def farthest(self, s):
        """Baseline 2: Manhattan distance to the FARTHEST undelivered stop x cheapest terrain cost.
        Admissible because the farthest stop must be visited at some point."""
        (r, c), done, _ = s
        left = self.p.all_done - done
        if not left:
            return 0
        return self.min_cost * max(abs(r - self.p.stops[i][0]) + abs(c - self.p.stops[i][1]) for i in left)

    def all(self):
        """Name -> function, used by experiments and the UI."""
        return {"ours": self.ours, "ours_no_fuel": self.ours_no_fuel,
                "manhattan": self.manhattan, "farthest": self.farthest}


def consistency_check(problem, h, max_states=200000):
    """Empirical consistency test: for every edge s->s' among reachable states (BFS order),
    check h(s) <= c(s,s') + h(s'). Edges where h(s) = inf are skipped (dead states stay dead).
    Why BFS sampling: it covers states near the start AND, given enough budget, deep ones."""
    start = problem.initial_state()
    seen, q = {start}, deque([start])
    edges = violations = 0
    worst = 0.0
    while q and len(seen) < max_states:
        s = q.popleft()
        hs = h(s)
        for _, s2, c in problem.successors(s):
            if hs < INF:
                edges += 1
                gap = hs - (c + h(s2))
                if gap > 1e-9:
                    violations += 1
                    worst = max(worst, gap)
            if s2 not in seen:
                seen.add(s2)
                q.append(s2)
    return {"states": len(seen), "edges": edges, "violations": violations, "worst_gap": worst}


def admissibility_on_path(problem, h, path):
    """Check h(s) <= true remaining cost for every state on an OPTIMAL path.
    Returns the list of h/true ratios (1.0 = perfectly informed, >1 would be a violation)."""
    total = problem.path_cost(path)
    out, g = [], 0
    for i, s in enumerate(path):
        if i:
            g += problem.w.cost[s[0][0]][s[0][1]]
        rem = total - g
        out.append((h(s), rem))
    return out
