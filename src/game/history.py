"""Validated game actions with undo and redo for a human-facing controller."""

from .moves import is_legal_move


class GameHistory:
    """Keep redo separate from GameState's search-oriented apply/undo stack."""

    def __init__(self, state):
        self.state = state
        self._moves = []
        self._redo = []

    def play(self, move):
        if self.state.winner() is not None or not is_legal_move(self.state, move):
            raise ValueError("illegal move")
        move = tuple(move)
        self.state.apply(move)
        self._moves.append(move)
        self._redo.clear()

    def undo(self):
        if not self._moves:
            raise ValueError("nothing to undo")
        move = self._moves.pop()
        self.state.undo(move)
        self._redo.append(move)
        return move

    def redo(self):
        if not self._redo:
            raise ValueError("nothing to redo")
        move = self._redo.pop()
        self.state.apply(move)
        self._moves.append(move)
        return move
