"""Quoridor rules: wall geometry, pawn moves with jumps, wall legality.

Everything here works on a state through duck typing (size, pawns, walls,
blocked, goal_reached), so this module does not import game.state. state.py
imports this module to delegate `legal_pawn_moves` and `is_legal_wall`.

Wall geometry (matches the UI):
  * a wall is (orient, row, col) anchored at the 2x2 block of cells whose
    top-left cell is (row, col), so 0 <= row, col <= size - 2;
  * "H" lies below row `row` and blocks the vertical steps between rows
    row and row+1 in columns col and col+1;
  * "V" lies right of column `col` and blocks the horizontal steps between
    columns col and col+1 in rows row and row+1.
"""
from functools import lru_cache

from .pathfinding import DIRECTIONS, has_path, path_edges, shortest_path

WALL_ORIENTS = ("H", "V")


@lru_cache(maxsize=None)
def wall_edges(orient, row, col):
    """The directed edges a wall blocks (4: two cell pairs, both directions).

    Cached because only a few hundred distinct walls exist and the AI asks
    for the same ones millions of times. The frozenset is immutable, so
    sharing the cached value is safe.
    """
    if orient == "H":
        pairs = (((row, col), (row + 1, col)),
                 ((row, col + 1), (row + 1, col + 1)))
    elif orient == "V":
        pairs = (((row, col), (row, col + 1)),
                 ((row + 1, col), (row + 1, col + 1)))
    else:
        raise ValueError(f"wall orientation must be 'H' or 'V', got {orient!r}")
    edges = set()
    for (r1, c1), (r2, c2) in pairs:
        edges.add((r1, c1, r2, c2))
        edges.add((r2, c2, r1, c1))
    return frozenset(edges)

# ----- pawn moves -----------------------------------------------------------


def _inside(size, row, col):
    return 0 <= row < size and 0 <= col < size


def pawn_moves(state, player=None):
    """Squares the player's pawn can move to (default: the player to move).

    Implements the step, the straight jump over an adjacent opponent, and the
    diagonal move when that straight jump is blocked by a wall or the edge.
    """
    if player is None:
        player = state.current
    size, blocked = state.size, state.blocked
    row, col = state.pawns[player]
    occupied = set(state.pawns) - {(row, col)}
    result = []
    for d_row, d_col in DIRECTIONS:
        n_row, n_col = row + d_row, col + d_col
        if not _inside(size, n_row, n_col) or (row, col, n_row, n_col) in blocked:
            continue
        if (n_row, n_col) not in occupied:
            result.append((n_row, n_col))
            continue
        # The opponent stands next to us with no wall in between: jump.
        j_row, j_col = n_row + d_row, n_col + d_col
        if (_inside(size, j_row, j_col)
                and (n_row, n_col, j_row, j_col) not in blocked
                and (j_row, j_col) not in occupied):
            result.append((j_row, j_col))
            continue
        # Straight jump blocked by a wall or the board edge: go around.
        for p_row, p_col in ((d_col, d_row), (-d_col, -d_row)):
            s_row, s_col = n_row + p_row, n_col + p_col
            if (_inside(size, s_row, s_col)
                    and (n_row, n_col, s_row, s_col) not in blocked
                    and (s_row, s_col) not in occupied):
                result.append((s_row, s_col))
    return result

# ----- wall legality --------------------------------------------------------


def _wall_fits(state, orient, row, col):
    """Geometry only: inside the board, no overlap, no crossing."""
    if orient not in WALL_ORIENTS:
        return False
    if not (0 <= row <= state.size - 2 and 0 <= col <= state.size - 2):
        return False
    walls = state.walls
    if (orient, row, col) in walls:
        return False
    other = "V" if orient == "H" else "H"
    if (other, row, col) in walls:        # same centre point: they would cross
        return False
    if orient == "H":                     # sharing a half with a neighbour
        return (("H", row, col - 1) not in walls
                and ("H", row, col + 1) not in walls)
    return (("V", row - 1, col) not in walls
            and ("V", row + 1, col) not in walls)


def _paths_survive(state, edges, path_sets=None):
    """True if both players could still reach their goal with `edges` added.

    path_sets[p] may hold the edges of player p's current shortest path. A
    wall that touches none of them leaves that path intact, so the BFS for
    that player is skipped (this is what makes move generation fast).
    """
    for player in range(len(state.pawns)):
        on_path = path_sets[player] if path_sets is not None else None
        if on_path is not None and edges.isdisjoint(on_path):
            continue
        if not has_path(state, player, extra_blocked=edges):
            return False
    return True


def is_legal_wall(state, orient, row, col):
    """Wall rules: geometry plus the path rule (BFS for both players).

    Does not check how many walls the player has left; callers do that.
    """
    if not _wall_fits(state, orient, row, col):
        return False
    return _paths_survive(state, wall_edges(orient, row, col))


def legal_walls(state, touching=None, check=None):
    """All legal walls as (orient, row, col), ignoring walls left.

    touching -- optional set of directed edges (same format as
    state.blocked); when given, only walls that block at least one of these
    edges are considered. The AI uses it to look at walls on the opponent's
    path only.
    """
    path_sets = [None] * len(state.pawns)
    for player in range(len(state.pawns)):
        path = shortest_path(state, player)
        if path is not None:
            path_sets[player] = path_edges(path)
    walls = []
    for orient in WALL_ORIENTS:
        for row in range(state.size - 1):
            for col in range(state.size - 1):
                if check is not None:
                    check()
                if not _wall_fits(state, orient, row, col):
                    continue
                edges = wall_edges(orient, row, col)
                if touching is not None and edges.isdisjoint(touching):
                    continue
                if _paths_survive(state, edges, path_sets):
                    walls.append((orient, row, col))
    return walls
