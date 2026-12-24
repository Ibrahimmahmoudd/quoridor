"""Quoridor game state: board data, apply/undo of moves, winner check.

Conventions shared with the UI and the AI:
  * a cell is (row, col); (0, 0) is the top-left square;
  * player 0 starts at the bottom centre and must reach row 0, player 1
    starts at the top centre and must reach the last row; in a four-player
    game player 2 starts at the left edge and must reach the right edge, and
    player 3 starts at the right edge and must reach the left edge;
  * a wall is (orient, row, col), see rules.py for the exact geometry;
  * a move is a plain tuple: ("move", row, col) or ("wall", orient, row, col).

The state is mutable: search code calls apply() and undo() instead of copying
the board. apply() trusts that the move is legal; check untrusted moves with
moves.is_legal_move() or play them through history.GameHistory.
"""
from . import rules


class GameState:
    """A Quoridor position for two or four players.

    Attributes
      size       board is size x size
      pawns      [(row, col)] per player, in player order
      walls      set of placed walls (orient, row, col)
      blocked    set of directed edges blocked by those walls; always equal to
                 the union of rules.wall_edges() of every wall, kept in sync
                 by apply/undo so move generation never rebuilds it
      walls_left [walls left] per player, in player order
      starting_walls  wall stock each player started with (kept for saving)
      current    index of the player to move
    """

    def __init__(self, size=9, walls=None, players=2):
        if size < 3:
            raise ValueError("board size must be at least 3")
        if players not in (2, 4):
            raise ValueError("players must be 2 or 4")
        if walls is None:
            walls = 10 if players == 2 else 5
        if walls < 0:
            raise ValueError("wall count cannot be negative")
        middle = size // 2
        self.size = size
        self.pawns = [(size - 1, middle), (0, middle)]
        if players == 4:
            self.pawns += [(middle, 0), (middle, size - 1)]
        self.walls = set()
        self.blocked = set()
        self.walls_left = [walls] * players
        self.starting_walls = walls
        self.current = 0
        self._undo_stack = []   # (move, previous pawn square or None)

    @classmethod
    def new(cls, size=9, walls=None, players=2):
        """A fresh game (the constructor the UI calls)."""
        return cls(size, walls, players)

    # ----- queries ----------------------------------------------------------

    def goal_row(self, player):
        if player not in (0, 1):
            raise ValueError("players 2 and 3 have column goals")
        return 0 if player == 0 else self.size - 1

    def goal_reached(self, player, square):
        """Whether a pawn has reached its opposing board edge."""
        row, col = square
        goals = (row == 0, row == self.size - 1,
                 col == self.size - 1, col == 0)
        return goals[player]

    def winner(self):
        """Index of the player standing on their goal row, else None."""
        for player in range(len(self.pawns)):
            if self.goal_reached(player, self.pawns[player]):
                return player
        return None

    def key(self):
        """Hashable snapshot of the position (for tests and for a
        transposition table). Does not include the undo history."""
        return (self.size, tuple(self.pawns), frozenset(self.walls),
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
        self.current = (player + 1) % len(self.pawns)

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
        player = (self.current - 1) % len(self.pawns)
        if last[0] == "move":
            self.pawns[player] = previous_square
        else:
            _, orient, row, col = last
            self.walls.remove((orient, row, col))
            self.blocked -= rules.wall_edges(orient, row, col)
            self.walls_left[player] += 1
        self.current = player
