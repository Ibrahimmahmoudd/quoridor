"""Move representation and move generation.

A move is a plain tuple, so it is hashable, comparable and easy to save:
    ("move", row, col)            move the pawn to that square
    ("wall", orient, row, col)    place a wall (orient is "H" or "V")

legal_moves() returns every legal move and is what the rules say.
candidate_moves() returns a much smaller set for the AI (see its docstring).
"""
from . import rules
from .pathfinding import path_edges, shortest_path


def pawn_move(row, col):
    return ("move", row, col)


def wall_move(orient, row, col):
    return ("wall", orient, row, col)


def is_pawn_move(move):
    return move[0] == "move"


def is_wall_move(move):
    return move[0] == "wall"


def legal_moves(state):
    """Every legal move for the player to move.

    Pawn moves come first. Wall moves are included only while the player
    still has walls left.
    """
    result = [pawn_move(r, c) for r, c in rules.pawn_moves(state)]
    if state.walls_left[state.current] > 0:
        result.extend(wall_move(*wall) for wall in rules.legal_walls(state))
    return result


def candidate_walls(state, check=None):
    """Legal walls that block an edge of the opponent's shortest path.

    A wall that misses that path cannot make the opponent's route longer, so
    for a path-length evaluation it is a wasted move. Cutting the number of
    wall moves from ~128 to a few dozen is what makes deeper search
    affordable.
    """
    player = state.current
    if state.walls_left[player] == 0:
        return []
    path = shortest_path(state, 1 - player)
    if path is None:
        return []
    return [wall_move(*wall)
            for wall in rules.legal_walls(state, touching=path_edges(path),
                                          check=check)]


def candidate_moves(state, check=None):
    """Pawn moves plus candidate_walls(): the move set the AI searches."""
    result = [pawn_move(r, c) for r, c in rules.pawn_moves(state)]
    result.extend(candidate_walls(state, check=check))
    return result


def is_legal_move(state, move):
    """Validate any move, including malformed ones coming from outside."""
    if not isinstance(move, (tuple, list)) or not move:
        return False
    if move[0] == "move" and len(move) == 3:
        if any(type(part) is not int for part in move[1:]):
            return False
        return (move[1], move[2]) in rules.pawn_moves(state)
    if move[0] == "wall" and len(move) == 4:
        if (not isinstance(move[1], str)
                or any(type(part) is not int for part in move[2:])):
            return False
        return (state.walls_left[state.current] > 0
                and rules.is_legal_wall(state, move[1], move[2], move[3]))
    return False
