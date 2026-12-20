"""Quoridor rules: wall geometry, pawn moves with jumps, wall legality.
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
    opponent = state.pawns[1 - player]
    result = []
    for d_row, d_col in DIRECTIONS:
        n_row, n_col = row + d_row, col + d_col
        if not _inside(size, n_row, n_col) or (row, col, n_row, n_col) in blocked:
            continue
        if (n_row, n_col) != opponent:
            result.append((n_row, n_col))
            continue
        # The opponent stands next to us with no wall in between: jump.
        j_row, j_col = n_row + d_row, n_col + d_col
        if (_inside(size, j_row, j_col)
                and (n_row, n_col, j_row, j_col) not in blocked):
            result.append((j_row, j_col))
            continue
        # Straight jump blocked by a wall or the board edge: go around.
        for p_row, p_col in ((d_col, d_row), (-d_col, -d_row)):
            s_row, s_col = n_row + p_row, n_col + p_col
            if (_inside(size, s_row, s_col)
                    and (n_row, n_col, s_row, s_col) not in blocked):
                result.append((s_row, s_col))
    return result

