"""Fixed-depth minimax opponent (Medium level)."""

from dataclasses import dataclass

from .evaluation import DEFAULT_WEIGHTS, WIN_SCORE, evaluate
from .ordering import ordered_moves


@dataclass(frozen=True)
class SearchResult:
    move: tuple
    score: int
    depth: int
    nodes: int


def search(state, depth=3, weights=DEFAULT_WEIGHTS):
    """Search at least three plies, without alpha-beta pruning."""
    if depth < 3:
        raise ValueError("Medium search depth must be at least 3")
    if state.winner() is not None:
        raise ValueError("the game is over")
    if len(state.pawns) != 2:
        raise ValueError("the AI supports two-player games")
    player = state.current
    nodes = 0

    def visit(remaining):
        nonlocal nodes
        nodes += 1
        if remaining == 0 or state.winner() is not None:
            return evaluate(state, player, weights)
        choices = ordered_moves(state, player)
        if state.current == player:
            best = -WIN_SCORE - 1
            for move in choices:
                state.apply(move)
                try:
                    best = max(best, visit(remaining - 1))
                finally:
                    state.undo(move)
            return best
        best = WIN_SCORE + 1
        for move in choices:
            state.apply(move)
            try:
                best = min(best, visit(remaining - 1))
            finally:
                state.undo(move)
        return best

    best_move = None
    best_score = -WIN_SCORE - 1
    for move in ordered_moves(state, player):
        state.apply(move)
        try:
            score = visit(depth - 1)
        finally:
            state.undo(move)
        if score > best_score:
            best_move, best_score = move, score
    return SearchResult(best_move, best_score, depth, nodes)


def choose_move(state, depth=3):
    return search(state, depth).move
