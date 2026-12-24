"""Alpha-beta search with an optional transposition table."""

import time
from dataclasses import dataclass

from .evaluation import DEFAULT_WEIGHTS, WIN_SCORE, evaluate
from .ordering import ordered_moves


class SearchTimeout(Exception):
    """Raised when an incomplete iteration must be discarded."""


@dataclass(frozen=True)
class SearchResult:
    move: tuple
    score: int
    depth: int
    nodes: int


def search(state, depth, *, deadline=None, table=None, preferred=None,
           use_table=True, weights=DEFAULT_WEIGHTS):
    """Search one complete depth and restore the supplied state on exit.

    ``table`` maps a (position, depth) to a score, bound type and best move.
    Bound types keep pruned results from being reused as exact scores.
    """
    if depth < 1:
        raise ValueError("depth must be positive")
    if state.winner() is not None:
        raise ValueError("the game is over")
    if len(state.pawns) != 2:
        raise ValueError("the AI supports two-player games")
    player = state.current
    nodes = 0
    table = table if table is not None else {}

    def check_time():
        if deadline is not None and time.monotonic() >= deadline:
            raise SearchTimeout

    def visit(remaining, alpha, beta):
        nonlocal nodes
        check_time()
        nodes += 1
        if remaining == 0 or state.winner() is not None:
            return evaluate(state, player, weights)
        key = (state.key(), remaining, player, weights)
        cached = table.get(key) if use_table else None
        alpha_start, beta_start = alpha, beta
        if cached is not None:
            value, bound, _ = cached
            if bound == "exact":
                return value
            if bound == "lower":
                alpha = max(alpha, value)
            else:
                beta = min(beta, value)
            if alpha >= beta:
                return value
        maximizing = state.current == player
        best = -WIN_SCORE - 1 if maximizing else WIN_SCORE + 1
        best_move = None
        for move in ordered_moves(state, player,
                                  preferred=cached[2] if cached else None,
                                  check=check_time):
            check_time()
            state.apply(move)
            try:
                value = visit(remaining - 1, alpha, beta)
            finally:
                state.undo(move)
            if (maximizing and value > best) or (not maximizing and value < best):
                best, best_move = value, move
            if maximizing:
                alpha = max(alpha, best)
            else:
                beta = min(beta, best)
            if alpha >= beta:
                break
        bound = ("upper" if best <= alpha_start else
                 "lower" if best >= beta_start else "exact")
        if use_table:
            table[key] = (best, bound, best_move)
        return best

    best_move = None
    best_score = -WIN_SCORE - 1
    alpha = -WIN_SCORE - 1
    for move in ordered_moves(state, player, preferred=preferred,
                              check=check_time):
        check_time()
        state.apply(move)
        try:
            value = visit(depth - 1, alpha, WIN_SCORE + 1)
        finally:
            state.undo(move)
        if value > best_score:
            best_move, best_score = move, value
        alpha = max(alpha, best_score)
    return SearchResult(best_move, best_score, depth, nodes)


def choose_move(state, depth=3):
    return search(state, depth).move
