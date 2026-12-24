"""Easy opponent: a reproducible greedy shortest-path policy."""

from game.moves import pawn_move
from game.pathfinding import shortest_distance
from game.rules import pawn_moves


def choose_move(state):
    """Move the pawn toward its goal; ties follow the rules' move order."""
    if state.winner() is not None:
        raise ValueError("the game is over")
    if len(state.pawns) != 2:
        raise ValueError("the AI supports two-player games")
    player = state.current
    squares = pawn_moves(state)
    row, col = min(squares, key=lambda square:
                   shortest_distance(state, player, start=square))
    return pawn_move(row, col)
