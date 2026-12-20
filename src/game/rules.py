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

