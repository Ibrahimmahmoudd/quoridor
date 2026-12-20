"""Quoridor game state: board data, apply/undo of moves, winner check.
"""
from . import rules


class GameState:
    """A Quoridor position for two players.

    Attributes
      size       board is size x size
      pawns      [(row, col) of player 0, (row, col) of player 1]
      walls      set of placed walls (orient, row, col)
      blocked    set of directed edges blocked by those walls; always equal to
                 the union of rules.wall_edges() of every wall, kept in sync
                 by apply/undo so move generation never rebuilds it
      walls_left [walls player 0 has left, walls player 1 has left]
      current    index of the player to move
    """

    def __init__(self, size=9, walls=10):
        if size < 3:
            raise ValueError("board size must be at least 3")
        if walls < 0:
            raise ValueError("wall count cannot be negative")
        middle = size // 2
        self.size = size
        self.pawns = [(size - 1, middle), (0, middle)]
        self.walls = set()
        self.blocked = set()
        self.walls_left = [walls, walls]
        self.current = 0
        self._undo_stack = []   # (move, previous pawn square or None)

    @classmethod
    def new(cls, size=9, walls=10):
        """A fresh game (the constructor the UI calls)."""
        return cls(size, walls)

    # ----- queries ----------------------------------------------------------

    def goal_row(self, player):
        return 0 if player == 0 else self.size - 1

    def winner(self):
        """Index of the player standing on their goal row, else None."""
        for player in (0, 1):
            if self.pawns[player][0] == self.goal_row(player):
                return player
        return None

    def key(self):
        """Hashable snapshot of the position (for tests and for a
        transposition table). Does not include the undo history."""
        return (tuple(self.pawns), frozenset(self.walls),
                tuple(self.walls_left), self.current)

    def legal_pawn_moves(self):
        """(row, col) squares the current pawn can move to, jumps included."""
        return rules.pawn_moves(self)

    def is_legal_wall(self, orient, row, col):
        """Overlap, crossing and path rule (not the walls-left count)."""
        return rules.is_legal_wall(self, orient, row, col)


    # ----- changing the position -------------------------------------------

    def apply(self, move):
        """Play `move` for the current player and pass the turn."""
        player = self.current
        if move[0] == "move":
            self._undo_stack.append((tuple(move), self.pawns[player]))
            self.pawns[player] = (move[1], move[2])
        else:
            _, orient, row, col = move
            self._undo_stack.append((tuple(move), None))
            self.walls.add((orient, row, col))
            self.blocked |= rules.wall_edges(orient, row, col)
            self.walls_left[player] -= 1
        self.current = 1 - player

    def undo(self, move):
        """Take back the most recent move, which must be `move`.

        Raises ValueError if there is nothing to undo or `move` is not the
        latest move; the state is left unchanged in that case.
        """
        if not self._undo_stack:
            raise ValueError("nothing to undo")
        last, previous_square = self._undo_stack[-1]
        if last != tuple(move):
            raise ValueError(f"can only undo the latest move {last}, "
                             f"not {tuple(move)}")
        self._undo_stack.pop()
        player = 1 - self.current       # the player who made that move
        if last[0] == "move":
            self.pawns[player] = previous_square
        else:
            _, orient, row, col = last
            self.walls.remove((orient, row, col))
            self.blocked -= rules.wall_edges(orient, row, col)
            self.walls_left[player] += 1
        self.current = player
