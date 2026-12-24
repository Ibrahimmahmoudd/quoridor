"""Move ordering shared by the search algorithms."""

from game import moves
from game.pathfinding import shortest_distance
from game.rules import wall_edges


def ordered_moves(state, player, preferred=None, check=None):
    """Place a known best move first, then promising pawn and wall moves.

    The candidate wall set is limited to walls intersecting one shortest
    opponent path. Every returned move is legal, but this selective set is a
    search heuristic: other legal walls remain available to human players.
    """
    choices = moves.candidate_moves(state, check=check)
    # Score every move from the point of view of the player to move at THIS
    # node. `player` is the root player of the search, which is the wrong side
    # at every other ply (kept in the signature so callers do not change).
    mover = state.current
    opponent = 1 - mover
    opponent_distance = shortest_distance(state, opponent)

    def score(move):
        if check is not None:
            check()
        if move == preferred:
            return 1_000_000
        if move[0] == "move":
            row, col = move[1:]
            if row == state.goal_row(mover):
                return 100_000
            distance = shortest_distance(state, mover, start=(row, col))
            return 1000 - 20 * distance
        # Estimate the wall's effect without mutating the position.
        edges = wall_edges(*move[1:])
        after = shortest_distance(state, opponent, extra_blocked=edges)
        return 100 + 20 * ((after or opponent_distance) - opponent_distance)

    return sorted(choices, key=score, reverse=True)
