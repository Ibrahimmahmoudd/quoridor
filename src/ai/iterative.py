"""Hard opponent: iterative deepening with a strict search deadline."""

import time
from dataclasses import dataclass
from typing import Optional

from game.moves import pawn_move
from game.rules import pawn_moves

from . import alphabeta


@dataclass(frozen=True)
class IterativeResult:
    move: tuple
    score: Optional[int]
    depth: int
    nodes: int
    elapsed: float


def search(state, time_limit=2.0, max_depth=20):
    """Return the best completed iteration, or a legal pawn move on timeout."""
    if time_limit <= 0 or max_depth < 1:
        raise ValueError("time_limit and max_depth must be positive")
    if state.winner() is not None:
        raise ValueError("the game is over")
    started = time.monotonic()
    # Keep a little reserve for Python and caller overhead after the search.
    deadline = started + max(0.0, time_limit - min(0.15, time_limit * 0.1))
    row, col = pawn_moves(state)[0]
    best_move = pawn_move(row, col)
    score = None
    completed = 0
    nodes = 0
    table = {}
    for depth in range(1, max_depth + 1):
        if time.monotonic() >= deadline:
            break
        try:
            result = alphabeta.search(state, depth, deadline=deadline,
                                      table=table, preferred=best_move)
        except alphabeta.SearchTimeout:
            break
        best_move, score, completed = result.move, result.score, depth
        nodes += result.nodes
        if abs(score) >= 100_000:
            break
    return IterativeResult(best_move, score, completed, nodes,
                           time.monotonic() - started)


def choose_move(state, time_limit=2.0):
    return search(state, time_limit).move
