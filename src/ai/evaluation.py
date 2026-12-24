"""Hand-designed position evaluation, always from one player's perspective."""

from game.pathfinding import shortest_distance
from game.rules import pawn_moves
from dataclasses import dataclass

WIN_SCORE = 100_000


@dataclass(frozen=True)
class EvaluationWeights:
    path: int = 20
    walls: int = 3
    mobility: int = 1


DEFAULT_WEIGHTS = EvaluationWeights()


def evaluate(state, player, weights=DEFAULT_WEIGHTS):
    """Reward progress, retained walls, and immediate pawn mobility.

    Path distance dominates wall stock: a step of progress is worth 20 points,
    while each unused wall is worth 3. Mobility breaks near ties. Terminal
    positions use a separate score larger than any nonterminal position.
    """
    winner = state.winner()
    if winner is not None:
        return WIN_SCORE if winner == player else -WIN_SCORE

    opponent = 1 - player
    own = shortest_distance(state, player)
    other = shortest_distance(state, opponent)
    # A valid game has both paths. This also makes malformed test positions safe.
    if own is None:
        return -WIN_SCORE
    if other is None:
        return WIN_SCORE
    return (weights.path * (other - own)
            + weights.walls * (state.walls_left[player] - state.walls_left[opponent])
            + weights.mobility * (len(pawn_moves(state, player))
                                  - len(pawn_moves(state, opponent))))
