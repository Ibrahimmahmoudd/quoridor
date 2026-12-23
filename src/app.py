"""Quoridor GUI: window, screen flow, input handling and AI turns.

Engine contract this file relies on
-----------------------------------
GameState.new(size, walls)            -> a fresh state
state.size, .pawns, .walls, .walls_left, .current
state.winner()                        -> None, or the winning player index
state.legal_pawn_moves()              -> iterable of (row, col), jumps included
state.is_legal_wall(orient, row, col) -> False for overlap, crossing, or a wall
                                         that cuts off a player's path
state.apply(move) / state.undo(move)  -> make / revert a move
moves.is_legal_move(state, move)      -> validates what the computer returns
Moves are plain tuples: ("move", row, col) and ("wall", orient, row, col).

AI contract
-----------
ai.make_player(level) -> object with choose_move(state) -> move
                         (imported when a Human vs Computer game starts)
"""
import copy
import random
import sys
import threading
import traceback

import pygame

from game.moves import is_legal_move
from game.state import GameState
from ui.board_view import BoardView, COLORS, PLAYER_COLORS
from ui.menus import (MODE_HVC, MODE_HVH, MainMenu, SidePanel, draw_banner,
                      make_fonts)

MARGIN = 30
BOARD_PX = 560
PANEL_W = 250
PANEL_X = MARGIN + BOARD_PX + MARGIN
WINDOW_SIZE = (PANEL_X + PANEL_W + MARGIN, BOARD_PX + 2 * MARGIN)
FPS = 60


class App:
    """Owns the window and decides what each event and frame does."""

    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Quoridor")
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        self.clock = pygame.time.Clock()
        self.fonts = make_fonts()
        self.menu = MainMenu(WINDOW_SIZE, self.fonts)
        self.panel = SidePanel(
            pygame.Rect(PANEL_X, MARGIN, PANEL_W, BOARD_PX), self.fonts)
        self.running = True
        self.in_menu = True

        # Per-game data; filled in by start_game().
        self.config = None
        self.view = None
        self.game = None
        self.ai = None
        self.ai_job = None          # {"done": bool, "move": move} while thinking
        self.names = ["Player 1", "Player 2"]
        self.subtitle = ""
        self.history = []           # [(player, move)] of moves played
        self.redo_stack = []        # moves undone and available to redo
        self.winner = None
        self.hints = set()
        self.preview = None         # (orient, row, col, is_legal) or None
        self.junction_orient = "H"  # orientation when pointing at a corner
        self.message = ""
        self.message_color = COLORS["muted"]

    # ----- main loop ------------------------------------------------------

    def run(self):
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif self.in_menu:
                    self._handle_menu_event(event)
                else:
                    self._handle_game_event(event)
            if not self.in_menu:
                self._update()
            self._draw()
            self.clock.tick(FPS)
        pygame.quit()

    # ----- game setup -----------------------------------------------------

    def start_game(self, config):
        """Called with the GameConfig chosen in the menu."""
        self.config = config
        self.view = BoardView(config.size, BOARD_PX, (MARGIN, MARGIN))
        if config.mode == MODE_HVC:
            self.names = ["Computer", "Computer"]
            self.names[config.human_player] = "You"
            self.subtitle = f"Human vs Computer - {config.level.title()}"
        else:
            self.names = ["Player 1", "Player 2"]
            self.subtitle = "Human vs Human"
        self.in_menu = False
        self._new_game()

    def _new_game(self):
        self._cancel_ai()
        cfg = self.config
        self.game = GameState.new(cfg.size, cfg.walls)
        self.ai = self._make_ai() if cfg.mode == MODE_HVC else None
        self.history = []
        self.redo_stack = []
        self.junction_orient = "H"
        self._say("")
        self._after_change()

    # ----- events ---------------------------------------------------------

    def _handle_menu_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.running = False
            return
        config = self.menu.handle_event(event)
        if config is not None:
            self.start_game(config)

    def _handle_game_event(self, event):
        action = self.panel.handle_event(event)
        if action:
            self._do_action(action)
        elif event.type == pygame.KEYDOWN:
            keys = {pygame.K_z: "undo", pygame.K_y: "redo",
                    pygame.K_n: "reset", pygame.K_ESCAPE: "menu"}
            if event.key in keys:
                self._do_action(keys[event.key])
            elif event.key == pygame.K_SPACE:
                self._flip_orientation()
        elif event.type == pygame.MOUSEMOTION:
            self._update_preview(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                self._click(event.pos)
            elif event.button == 3:
                self._flip_orientation()

    def _do_action(self, action):
        if action == "undo":
            self._undo()
        elif action == "redo":
            self._redo()
        elif action == "reset":
            self._new_game()
        elif action == "menu":
            self._cancel_ai()
            self.in_menu = True

    def _flip_orientation(self):
        self.junction_orient = "V" if self.junction_orient == "H" else "H"
        self._update_preview(pygame.mouse.get_pos())

    def _click(self, pos):
        """Left click: play a pawn move or a wall if it is legal."""
        if not self._human_can_act():
            return
        hit = self.view.hit_test(pos, self.junction_orient)
        if hit is None:
            return
        if hit[0] == "cell":
            cell = (hit[1], hit[2])
            if cell in self.hints:
                self._play(("move", *cell))
            else:
                self._say("Invalid move: pick one of the green squares.",
                          "warn")
            return
        _, orient, row, col = hit
        if self.game.walls_left[self.game.current] == 0:
            self._say("You have no walls left.", "warn")
        elif self.game.is_legal_wall(orient, row, col):
            self._play(("wall", orient, row, col))
        else:
            self._say("Illegal wall: it overlaps or crosses another wall, "
                      "or it would block a player's path.", "warn")

    # ----- playing, undo, redo --------------------------------------------

    def _play(self, move):
        """Apply a move made by a human or by the AI."""
        player = self.game.current
        self.game.apply(move)
        self.history.append((player, move))
        self.redo_stack.clear()
        self._say("")
        self._after_change()

    def _can_undo(self):
        if self.config.mode == MODE_HVH:
            return bool(self.history)
        # Against the computer, undo takes back the human's last move
        # (and the reply to it), so the human is always the one to move.
        return any(p == self.config.human_player for p, _ in self.history)

    def _undo(self):
        if not self._can_undo():
            self._say("Nothing to undo.")
            return
        self._cancel_ai()
        while True:
            player, move = self.history.pop()
            self.game.undo(move)
            self.redo_stack.append((player, move))
            if (self.config.mode == MODE_HVH
                    or player == self.config.human_player):
                break
        self._say("")
        self._after_change()

    def _redo(self):
        if not self.redo_stack:
            self._say("Nothing to redo.")
            return
        self._cancel_ai()
        self._replay_one()
        # Against the computer, also replay its answer so the human is up.
        while self.redo_stack and not self._is_human_turn():
            self._replay_one()
        self._say("")
        self._after_change()

    def _replay_one(self):
        player, move = self.redo_stack.pop()
        self.game.apply(move)
        self.history.append((player, move))

    # ----- derived state --------------------------------------------------

    def _is_human_turn(self):
        return (self.config.mode == MODE_HVH
                or self.game.current == self.config.human_player)

    def _human_can_act(self):
        return self.winner is None and self._is_human_turn()

    def _after_change(self):
        """Recompute everything that depends on the position."""
        self.winner = self.game.winner()
        self.hints = (set(self.game.legal_pawn_moves())
                      if self._human_can_act() else set())
        self._update_preview(pygame.mouse.get_pos())

    def _update_preview(self, pos):
        """Compute the wall ghost under the pointer (green legal, red not)."""
        self.preview = None
        if not self._human_can_act():
            return
        hit = self.view.hit_test(pos, self.junction_orient)
        if hit and hit[0] == "wall":
            _, orient, row, col = hit
            ok = (self.game.walls_left[self.game.current] > 0
                  and self.game.is_legal_wall(orient, row, col))
            self.preview = (orient, row, col, ok)

    def _say(self, text, kind="info"):
        self.message = text
        self.message_color = COLORS["warn"] if kind == "warn" else COLORS["muted"]

    def _headline(self):
        """Text and colour of the turn indicator."""
        if self.winner is not None:
            name = self.names[self.winner]
            text = f"{name} win!" if name == "You" else f"{name} wins!"
            return text, PLAYER_COLORS[self.winner]
        current = self.game.current
        if self.ai_job is not None:
            return "Computer is thinking...", PLAYER_COLORS[current]
        name = self.names[current]
        text = "Your turn" if name == "You" else f"{name}'s turn"
        return text, PLAYER_COLORS[current]

def main():
    App().run()
