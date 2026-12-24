"""Shortest-path search on the Quoridor board (BFS).

Used for the path rule (a wall may never trap a player), by the greedy AI and
by the evaluation function (difference of shortest path lengths).

The functions only need these attributes of a state: size, blocked, pawns and
goal_reached(player, square). `blocked` is a set of directed edges (r1, c1, r2, c2): a pawn
may not step from (r1, c1) to (r2, c2). Both directions of a blocked edge are
stored, so a lookup never has to try the reverse order.

Pawns are ignored on purpose: the path rule and the evaluation are about
walls only, and ignoring the other pawn keeps the search cheap.
"""
from collections import deque

DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))  # up, down, left, right
NO_EXTRA = frozenset()


def _search(size, blocked, start, is_goal, extra):
    """BFS from start to any cell on the goal edge.

    `extra` holds additional blocked edges, so a wall can be tested without
    placing it. Returns (goal_cell, parents); goal_cell is None when the goal
    row cannot be reached. `parents` maps each visited cell to the cell it was
    reached from, which lets callers rebuild the path.
    """
    parent = {start: None}
    if is_goal(start):
        return start, parent
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        row, col = cell
        for d_row, d_col in DIRECTIONS:
            n_row, n_col = row + d_row, col + d_col
            if not (0 <= n_row < size and 0 <= n_col < size):
                continue
            nxt = (n_row, n_col)
            if nxt in parent:
                continue
            edge = (row, col, n_row, n_col)
            if edge in blocked or edge in extra:
                continue
            parent[nxt] = cell
            if is_goal(nxt):
                return nxt, parent
            queue.append(nxt)
    return None, parent


def shortest_path(state, player, start=None, extra_blocked=NO_EXTRA):
    """Cells from `start` to the goal row, both included.

    `start` defaults to the player's pawn. Returns None if the goal row is
    unreachable. Ties are broken by DIRECTIONS order, so results repeat.
    """
    if start is None:
        start = state.pawns[player]
    goal, parent = _search(state.size, state.blocked, start,
                           lambda cell: state.goal_reached(player, cell), extra_blocked)
    if goal is None:
        return None
    path = []
    cell = goal
    while cell is not None:
        path.append(cell)
        cell = parent[cell]
    path.reverse()
    return path


def shortest_distance(state, player, start=None, extra_blocked=NO_EXTRA):
    """Number of steps of the shortest path, or None if there is none.

    Does not build the path, so it is the cheaper call for evaluation.
    """
    if start is None:
        start = state.pawns[player]
    goal, parent = _search(state.size, state.blocked, start,
                           lambda cell: state.goal_reached(player, cell), extra_blocked)
    if goal is None:
        return None
    steps = 0
    cell = goal
    while parent[cell] is not None:
        cell = parent[cell]
        steps += 1
    return steps


def has_path(state, player, start=None, extra_blocked=NO_EXTRA):
    """True if the player can still reach the goal row."""
    if start is None:
        start = state.pawns[player]
    goal, _ = _search(state.size, state.blocked, start,
                      lambda cell: state.goal_reached(player, cell), extra_blocked)
    return goal is not None


def path_edges(path):
    """Directed edges used by a path, in both directions.

    Same format as `state.blocked`, so `wall_edges(...).isdisjoint(...)` tells
    whether a wall touches the path.
    """
    edges = set()
    for (r1, c1), (r2, c2) in zip(path, path[1:]):
        edges.add((r1, c1, r2, c2))
        edges.add((r2, c2, r1, c1))
    return edges
