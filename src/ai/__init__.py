"""Classical Quoridor opponents.

All levels expose ``choose_move(state)`` and leave the supplied state unchanged.
Moves use the tuples defined in :mod:`game.moves`.
"""

from .easy import choose_move as easy_move
from .minimax import choose_move as medium_move
from .iterative import choose_move as hard_move

__all__ = ["easy_move", "medium_move", "hard_move"]
