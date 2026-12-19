"""Part C: the reduced game against the CHASER, from-scratch Minimax and Alpha-Beta.

Game state s = (agent_cell, chaser_cell, delivered, fuel). Players alternate one move each;
'A' = our agent, 'C' = chaser. The game is REDUCED in three ways (full-grid game search is too big):
  1. it is only played when the chaser is close (trigger distance),
  2. both players may only use cells inside a (2r+1)x(2r+1) window around our agent's cell at the root,
  3. search is cut off at a fixed depth and leaves are scored by an evaluation function.
"""
from collections import deque

from heuristics import Heuristics
from search import DeliveryProblem
from world import TERRAIN_ORDER

WIN, LOSS = 1000.0, -1000.0


def all_pairs_steps(world, moves=None):
    """dist_to[target][cell] = fewest moves from cell to target, for every target, using the move
    function `moves` (agent moves by default, or the chaser's restricted moves).
    Why precompute all pairs: chaser pursuit and the evaluation function ask 'how many moves
    can the chaser reach us in' thousands of times per game; ~270 reverse BFS runs take <1 s once."""
    moves = moves or world.moves
    rev = {}
    for r in range(world.n):
        for c in range(world.n):
            if world.grid[r][c] >= 0:
                for v, _ in moves((r, c)):
                    rev.setdefault(v, []).append((r, c))
    out = {}
    for t in rev:
        dist, q = {t: 0}, deque([t])
        while q:
            v = q.popleft()
            for u in rev.get(v, []):
                if u not in dist:
                    dist[u] = dist[v] + 1
                    q.append(u)
        out[t] = dist
    return out


class Context:
    """Shared, precomputed data for one world: delivery problem, heuristic tables, distances, weights.
    Why one object: the simulator, both games and the experiments all need the same tables."""

    def __init__(self, world, weights, window_radius=5, chaser_terrain=("road", "grass")):
        self.w = world
        self.problem = DeliveryProblem(world)
        self.H = Heuristics(self.problem)
        self.weights = dict(weights)
        self.r = window_radius
        allowed = {TERRAIN_ORDER.index(t) for t in chaser_terrain}
        self.chaser_ok = lambda cell: world.grid[cell[0]][cell[1]] in allowed
        self.dist_to = all_pairs_steps(world)                              # agent's graph
        self.cdist = all_pairs_steps(world, self.chaser_moves)              # chaser's graph
        self._threat = {}
        self.plans = {}                                 # A* plan cache used by simulator.plan_from

    def chaser_moves(self, cell):
        """Chaser's legal moves: one-way rule respected, only its allowed terrain (road vehicle)."""
        return [(nb, d) for nb, d in self.w.moves(cell) if self.chaser_ok(nb)]

    def chase_dist(self, a, c):
        """Moves the chaser needs to reach our cell. If our cell is terrain it cannot enter (mud/ford),
        it is the moves to the nearest cell NEXT to us, + 1, i.e. how close the threat really is.
        99 = it cannot get near us at all (one-way streets / terrain). Cached: called very often."""
        key = (a, c)
        if key not in self._threat:
            if self.chaser_ok(a):
                d = self.cdist.get(a, {}).get(c, 99)
            else:
                d = min([self.cdist.get(nb, {}).get(c, 99) + 1 for nb, _ in self.w.moves(a)] + [99])
            self._threat[key] = min(d, 99)
        return self._threat[key]

    def in_window(self, cell, centre):
        """Chebyshev-distance window test: the reduced game ignores everything outside it."""
        return max(abs(cell[0] - centre[0]), abs(cell[1] - centre[1])) <= self.r

    def agent_children(self, s, centre):
        """Agent moves = Part B successors (one-way, fuel, Heavy Cargo, refuel, deliver) inside the window."""
        a, c, done, fuel = s
        return [(nxt[0], c, nxt[1], nxt[2]) for _, nxt, _ in self.problem.successors((a, done, fuel))
                if self.in_window(nxt[0], centre)]

    def chaser_children(self, s, centre):
        """Chaser moves: any legal move (one-way respected, no fuel) inside the window; stays if stuck."""
        a, c, done, fuel = s
        kids = [(a, nb, done, fuel) for nb, _ in self.chaser_moves(c) if self.in_window(nb, centre)]
        return kids or [s]

    def evaluate(self, s):
        """OUR evaluation function (agent's point of view, higher = better for us). 5 features:
        chase   : moves the chaser needs to reach us (capped at 10) -> safety
        progress: -(our Part B heuristic, true remaining-cost lower bound)/10 -> keep delivering
        cargo   : -(parcels on board)*5 -> rewards each delivery; offsets the jump in 'progress'
                  after a delivery and reflects Heavy Cargo (each parcel raises fuel burn)
        fuel    : fuel slack = (fuel - burn * moves to nearest station) / burn, clipped to [-10, 10]
                  -> spare moves before we MUST refuel; Heavy-Cargo aware through 'burn'
        escape  : number of legal moves from our cell -> dead ends and one-way corridors are traps"""
        a, c, done, fuel = s
        wt = self.weights
        onboard = len(self.problem.stops) - len(done)
        chase = min(self.chase_dist(a, c), 10)
        progress = -self.H.ours_no_fuel((a, done, fuel)) / 10
        if self.w.fuel_on:
            burn = self.w.burn(onboard)
            slack = (fuel - burn * self.H.steps_station.get(a, 99)) / burn
            slack = max(-10.0, min(10.0, slack))
        else:
            slack = 0.0
        escape = sum(1 for _ in self.w.moves(a))
        return (wt["chase"] * chase + wt["progress"] * progress - wt["cargo"] * onboard * 5
                + wt["fuel"] * slack + wt["escape"] * escape)

    def terminal(self, s, depth_left):
        """Utility of a finished game, or None. Captures are worse the SOONER they happen
        (bigger depth_left), wins are better the sooner they happen."""
        a, c, done, fuel = s
        if a == c:
            return LOSS - depth_left
        if done == self.problem.all_done:
            return WIN + depth_left
        if self.H.fuel_dead((a, done, fuel)):          # can no longer reach any station or stop
            return LOSS - depth_left
        return None


class AgentGame:
    """Our decision problem: agent = MAX with our evaluation, chaser = MIN.
    `recent` (anti-loop, empty by default = original behaviour): (agent, chaser, delivered) states seen in the
    last few turns; a leaf that recreates one loses `penalty` and such moves are searched last."""
    max_player = "A"

    def __init__(self, ctx, recent=(), penalty=0.0):
        self.ctx = ctx
        self.recent = set(recent)
        self.penalty = penalty

    def children(self, s, mover, centre):
        return self.ctx.agent_children(s, centre) if mover == "A" else self.ctx.chaser_children(s, centre)

    def terminal(self, s, depth_left):
        return self.ctx.terminal(s, depth_left)

    def evaluate(self, s):
        """Our evaluation, minus the repetition penalty. Why: depth-limited search has no memory, so "step back,
        step forward" can look best every turn (horizon effect); the penalty makes a repeated state look worse."""
        v = self.ctx.evaluate(s)
        return v - self.penalty if self.recent and s[:3] in self.recent else v


class ChaserGame(AgentGame):
    """The rival's decision problem: chaser = MAX of its OWN simple utility (get close, catch us);
    it assumes our agent is a pure evader (MIN). Why not zero-sum with our evaluation: the chaser's
    behaviour must not change while we tune OUR weights, or tuning would chase a moving target."""
    max_player = "C"

    def terminal(self, s, depth_left):
        a, c, done, _ = s
        if a == c:
            return WIN + depth_left
        if done == self.ctx.problem.all_done:
            return LOSS
        return None

    def evaluate(self, s):
        return -self.ctx.chase_dist(s[0], s[1])


def order_children(kids, mover, ctx, recent=()):
    """OUR move ordering. Agent: deliveries/refuels first, then moves that put the most distance
    between us and the chaser, then moves closer to the next stop. Chaser: moves that get closest
    to us first. Why: alpha-beta prunes most when the best move is searched first, and fleeing
    (agent) / approaching (chaser) are usually the best moves in a pursuit game."""
    if mover == "A":
        def key(k):
            a, c, done, fuel = k
            bonus = (a in ctx.w.stations) + (a in ctx.problem.idx and ctx.problem.idx[a] not in done)
            near = min((ctx.H.D[i].get(a, 999) for i in ctx.problem.all_done - done), default=0)
            return (k[:3] in recent, -bonus, -ctx.chase_dist(a, c), near)   # repeated states last (anti-loop)
    else:
        def key(k):
            return ctx.chase_dist(k[0], k[1])
    return sorted(kids, key=key)


def _other(p):
    return "C" if p == "A" else "A"


def minimax(game, s, depth, mover, centre, stats):
    """Plain Minimax: explores EVERY node to the depth limit. stats['nodes'] counts visited nodes."""
    stats["nodes"] += 1
    t = game.terminal(s, depth)
    if t is not None:
        return t
    if depth == 0:
        return game.evaluate(s)
    kids = game.children(s, mover, centre)
    if not kids:                                   # agent with no legal move = out of fuel / trapped
        return LOSS if game.max_player == "A" else WIN
    vals = [minimax(game, k, depth - 1, _other(mover), centre, stats) for k in kids]
    return max(vals) if mover == game.max_player else min(vals)


def alphabeta(game, s, depth, mover, centre, stats, alpha=-1e18, beta=1e18, order=True):
    """Alpha-Beta: same value as Minimax, but stops exploring a branch as soon as it is proven
    irrelevant (alpha >= beta). With order=True, children are sorted by our move ordering."""
    stats["nodes"] += 1
    t = game.terminal(s, depth)
    if t is not None:
        return t
    if depth == 0:
        return game.evaluate(s)
    kids = game.children(s, mover, centre)
    if not kids:
        return LOSS if game.max_player == "A" else WIN
    if order:
        kids = order_children(kids, mover, game.ctx, getattr(game, "recent", ()))
    if mover == game.max_player:
        v = -1e18
        for k in kids:
            v = max(v, alphabeta(game, k, depth - 1, _other(mover), centre, stats, alpha, beta, order))
            alpha = max(alpha, v)
            if alpha >= beta:
                stats["cutoffs"] = stats.get("cutoffs", 0) + 1
                break
        return v
    v = 1e18
    for k in kids:
        v = min(v, alphabeta(game, k, depth - 1, _other(mover), centre, stats, alpha, beta, order))
        beta = min(beta, v)
        if alpha >= beta:
            stats["cutoffs"] = stats.get("cutoffs", 0) + 1
            break
    return v


def best_move(game, s, depth, algo="alphabeta", order=True):
    """Root decision for whichever player is MAX in `game`. Returns (best child, value, nodes).
    Ties are broken by our move ordering, so the result is deterministic."""
    mover = game.max_player
    centre = s[0]                                   # window is centred on OUR agent at the root
    kids = game.children(s, mover, centre)
    if not kids:
        return None, (LOSS if mover == "A" else WIN), 1
    kids = order_children(kids, mover, game.ctx, getattr(game, "recent", ()))
    stats = {"nodes": 1}
    best, best_v, alpha = None, -1e18, -1e18
    for k in kids:
        if algo == "minimax":
            v = minimax(game, k, depth - 1, _other(mover), centre, stats)
        else:
            v = alphabeta(game, k, depth - 1, _other(mover), centre, stats, alpha, 1e18, order)
        if v > best_v:
            best, best_v = k, v
        alpha = max(alpha, best_v)
    return best, best_v, stats["nodes"]
