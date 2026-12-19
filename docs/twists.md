# Twist rules — instance fb8c20d6

Stamp: Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

The generator only gives twist **names**. We derive every twist parameter in
`src/make_instance_json.py` with `numpy.random.default_rng(seed)`, where
`seed = sha256("467741|470427|486743|twists")[:16]` (the sorted CMS IDs plus the tag `twists`).
So anyone with our CMS IDs gets exactly the same twists. The results are stored in `instance.json`.
Any value can be overridden live in `config.yaml → overrides`, and each twist can be switched
on or off in `config.yaml → twists_enabled`.

Grid convention: a cell is `(row, col)`. Row 0 is at the top, so **N** = row−1, **S** = row+1,
**E** = col+1, **W** = col−1. Moves are 4-connected.

## Twist 1: Fuel limit with charging stations (assigned)

| Parameter | Value | How it was chosen |
|---|---|---|
| Charging stations | (13,8), (11,12), (14,12), (9,12) | rng picks 3 or 4 (it picked 4) random free cells, never the start or a stop |
| Capacity drawn | 85 | `rng.integers(60, 91)` |
| Minimum feasible capacity | **117** | smallest tank for which a search finds a full delivery |
| **Fuel capacity used** | **140** | `max(drawn, round(1.2 × 117))` |

Rules:
- The agent starts with a full tank (140).
- Every move burns fuel (the amount is set by Twist 3).
- Entering a charging station refuels the tank to full. A station can be used any number of times.
- If fuel would drop below 0, the move cannot be made. Running out of fuel means **failure**.
- So fuel is part of the search state: two visits to the same cell with the same deliveries
  but different fuel are different situations, because one may be able to reach the next stop and the other may not.

Why the 1.2 margin: the drawn value (85) could not finish the job, and the exact minimum (117)
leaves no room for error. Slip probability is 0.18, so the real path is longer than the planned one.
A 20% buffer keeps fuel a real constraint while still letting a slipping agent finish most of the time.

**Solvability check:** `fuel_feasible()` searches over (cell, delivered-set) and keeps only
the largest fuel value seen for each pair. This shortcut is safe because, with the same position and the same
deliveries, having more fuel is never worse (dominance). The check confirms that capacity 140 is feasible and
that 116 is not.

## Twist 2: One-way streets (assigned)

5 one-way corridors (17 cells), all on road cells:

| Corridor | Cells | Direction |
|---|---|---|
| column 0 | (3,0) (4,0) (5,0) | S ↓ |
| row 5 | (5,3) … (5,6) | E → |
| column 13 | (6,13) (7,13) (8,13) | N ↑ |
| row 16 | (16,1) (16,2) (16,3) | E → |
| row 19 | (19,8) … (19,11) | E → |

How they are chosen: we find every maximal straight run of road cells of length ≥ 3, shuffle the runs with
rng, and give each one a random direction along its axis. We keep a run **only if** all key cells
(start, every stop, every station) can still reach each other, in both directions. The target was 4–6
corridors; rng picked 5, and no run had to be rejected.

**Transition rule** (`world.move_allowed`): a move from A to B in direction d is illegal if it goes
**against** the arrow of A or of B. Perpendicular moves are allowed, so you can turn into or out of a
one-way street from the side, like a real street. This changes the transition model:
`neighbors()` is the one place that produces successors, and every planner uses it.

**Check:** a directed BFS from the start reaches every key cell, and a directed BFS from every key cell
reaches the start. So every stop can be reached, and the agent can always drive back out of it.

## Twist 3: Heavy Cargo (our proposal)

> Fuel used per move = 1 + (number of parcels still on board). The agent starts with all 5
> parcels, so at first each move burns 6 fuel. After the last delivery each move burns 1. **Path cost** is still
> the terrain cost. Heavy Cargo affects **fuel only**.

- No extra state variable is needed: parcels on board = 5 − |delivered set|, and the delivered set is already in the state.
- The parcel count is taken **before** the move (you carry the parcel while driving into the stop).
- This makes **delivery order matter for fuel**. Delivering a nearby stop early makes every later move cheaper,
  even if that order is not the cheapest in terrain cost.

Effect on our instance (minimum feasible tank):

| Setting | Min capacity |
|---|---|
| All twists on | 117 |
| Heavy Cargo **off** (burn 1 per move) | 26 |
| One-way streets off | 117 (our corridors are not on the fuel-critical route) |
| No charging stations | 247 |

Heavy Cargo makes the fuel constraint about 4.5× tighter. Without the stations, the tank would need to be more than twice as large.
