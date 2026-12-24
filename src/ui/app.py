"""Quoridor GUI: window, screen flow, input handling and AI turns.

This module is the glue between the view code (board_view.py, menus.py) and
the rest of the project (game/, ai/, persistence/).

Contract with the rest of the project
-------------------------------------
GameState.new(size, walls, players)   -> a fresh state (walls=None: default stock)
state.size, .pawns, .walls, .walls_left, .current, .starting_walls
state.winner()                        -> None, or the winning player's index
state.legal_pawn_moves()              -> iterable of (row, col), jumps included
state.is_legal_wall(orient, row, col) -> False for overlap, crossing, or a wall
                                         that cuts off a player's path
GameHistory(state)                    -> play / undo / redo with validation, plus
                                         .moves .can_undo .can_redo. The GUI
                                         never calls state.apply() itself.
moves.is_legal_move(state, move)      -> validates what the computer returns
save_game(state, path) / load_game(path)   (OSError or ValueError on failure)
Moves are plain tuples: ("move", row, col) and ("wall", orient, row, col).

AI contract (imported when a Human vs Computer game starts)
-----------------------------------------------------------
ai.easy_move(state), ai.medium_move(state), ai.hard_move(state, seconds)
each returns a move tuple for the player to move.
"""
import copy
import random
import sys
import threading
import traceback

import pygame

from game.history import GameHistory
from game.moves import is_legal_move
from game.state import GameState
from persistence.save_load import load_game, save_game
from ui.board_view import BoardView, COLORS, PLAYER_COLORS
from ui.menus import (GOALS, MODE_4P, MODE_HVC, MODE_HVH, MainMenu, SidePanel,
                      draw_banner, make_fonts, player_count)

MARGIN = 30
BOARD_PX = 560
PANEL_W = 300
PANEL_H = 600
PANEL_X = MARGIN + BOARD_PX + MARGIN
WINDOW_SIZE = (PANEL_X + PANEL_W + MARGIN, PANEL_H + 2 * MARGIN)
BOARD_Y = (WINDOW_SIZE[1] - BOARD_PX) // 2
FPS = 60
HARD_SECONDS = 2.0                  # time limit per move of the Hard level
SAVE_PATH = "quoridor_save.json"    # Save / Load use this file in the working folder


class _MovePlayer:
    """Gives a plain move function the choose_move(state) shape the AI thread uses."""

    def __init__(self, function):
        self.choose_move = function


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
            pygame.Rect(PANEL_X, MARGIN, PANEL_W, PANEL_H), self.fonts)
        self.running = True
        self.in_menu = True

        # Per-game data; filled in by start_game().
        self.config = None
        self.view = None
        self.game = None
        self.log = None             # GameHistory: every move goes through it
        self.ai = None
        self.ai_job = None          # {"done": bool, "move": move} while thinking
        self.names = ["Player 1", "Player 2"]
        self.subtitle = ""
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
        self.in_menu = False
        self._new_game()

    def _new_game(self):
        self._cancel_ai()
        cfg = self.config
        self._adopt(GameState.new(cfg.size, cfg.walls, player_count(cfg.mode)))

    def _adopt(self, state):
        """Make `state` the game on screen (a fresh game or a loaded one)."""
        self._cancel_ai()
        self.game = state
        self.log = GameHistory(state)
        cfg = self.config
        # A loaded game decides the number of players, the size and the stock.
        mode = cfg.mode
        if len(state.pawns) == 4:
            mode = MODE_4P
        elif mode == MODE_4P:
            mode = MODE_HVH
        self.config = cfg._replace(mode=mode, size=state.size,
                                   walls=state.starting_walls)
        self.view = BoardView(state.size, BOARD_PX, (MARGIN, BOARD_Y))
        self.ai = self._make_ai() if mode == MODE_HVC else None
        self._set_names()
        self.junction_orient = "H"
        self._say("")
        self._after_change()

    def _set_names(self):
        cfg = self.config
        if cfg.mode == MODE_HVC:
            self.names = ["Computer", "Computer"]
            self.names[cfg.human_player] = "You"
            self.subtitle = f"Human vs Computer - {cfg.level.title()}"
        elif cfg.mode == MODE_4P:
            self.names = [f"Player {i + 1}" for i in range(4)]
            self.subtitle = "4 players (local)"
        else:
            self.names = ["Player 1", "Player 2"]
            self.subtitle = "Human vs Human"
        if cfg.size != 9:
            self.subtitle += f" - {cfg.size}x{cfg.size}"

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
            keys = {pygame.K_z: "undo", pygame.K_y: "redo", pygame.K_n: "reset",
                    pygame.K_s: "save", pygame.K_l: "load",
                    pygame.K_ESCAPE: "menu"}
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
        elif action == "save":
            self._save()
        elif action == "load":
            self._load()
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
            self._say("Illegal wall: overlaps a wall or blocks a path.", "warn")

    # ----- playing, undo, redo --------------------------------------------

    def _play(self, move):
        """Play a move for the player to move. Returns False if it was refused."""
        try:
            self.log.play(move)             # validates, then applies
        except ValueError:
            self._say("That move is not allowed.", "warn")
            return False
        self._say("")
        self._after_change()
        return True

    def _can_undo(self):
        if not self.log.can_undo:
            return False
        if self.config.mode != MODE_HVC:
            return True
        # Against the computer, undo takes back the human's last move (and the
        # reply to it), so there must be a human move to take back. The player
        # of the i-th of `count` moves is (current - (count - i)) % players.
        count, players = len(self.log.moves), len(self.game.pawns)
        return any((self.game.current - (count - i)) % players
                   == self.config.human_player for i in range(count))

    def _undo(self):
        if not self._can_undo():
            self._say("Nothing to undo.")
            return
        self._cancel_ai()
        players = len(self.game.pawns)
        while True:
            mover = (self.game.current - 1) % players
            self.log.undo()
            if self.config.mode != MODE_HVC or mover == self.config.human_player:
                break
        self._say("")
        self._after_change()

    def _redo(self):
        if not self.log.can_redo:
            self._say("Nothing to redo.")
            return
        self._cancel_ai()
        self.log.redo()
        # Against the computer, also replay its answer so the human is up.
        while self.log.can_redo and not self._is_human_turn():
            self.log.redo()
        self._say("")
        self._after_change()

    # ----- saving and loading ---------------------------------------------

    def _save(self):
        try:
            save_game(self.game, SAVE_PATH)
        except OSError as error:
            self._say(f"Could not save: {error.strerror or error}", "warn")
        else:
            self._say(f"Game saved to {SAVE_PATH}.")

    def _load(self):
        try:
            state = load_game(SAVE_PATH)
        except FileNotFoundError:
            self._say(f"No saved game found ({SAVE_PATH}).", "warn")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            # Any unreadable or invalid file ends up here; the game goes on.
            self._say(f"Could not load the save file: {error}", "warn")
        else:
            self._adopt(state)
            self._say("Game loaded.")

    # ----- derived state --------------------------------------------------

    def _is_human_turn(self):
        return (self.config.mode != MODE_HVC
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

    # ----- computer player ------------------------------------------------

    def _make_ai(self):
        """The computer player for the chosen level.

        The ai package is imported here, not at the top of the file, so Human
        vs Human games (and the UI tests) do not need it.
        """
        import ai
        level = self.config.level
        if level == "hard":
            return _MovePlayer(lambda state: ai.hard_move(state, HARD_SECONDS))
        return _MovePlayer(ai.easy_move if level == "easy" else ai.medium_move)

    def _update(self):
        """Per-frame work: start the AI when it is its turn, collect its move."""
        if self.winner is not None or self._is_human_turn():
            return
        if self.ai_job is None:
            self._start_ai()
        elif self.ai_job["done"]:
            move = self.ai_job["move"]
            self.ai_job = None
            self._play(move)

    def _start_ai(self):
        """Run the AI in a background thread so the window stays responsive.

        The thread works on deep copies, never on self.game, because search
        applies and undoes moves and the UI must not draw a half-searched
        position. Dropping self.ai_job (reset / undo / menu) discards a
        result that is no longer wanted. Whatever the AI returns is checked
        with is_legal_move: a crash, None or an illegal move is replaced by a
        random legal pawn move, so an AI bug can never corrupt the game.
        """
        snapshot = copy.deepcopy(self.game)
        backup = copy.deepcopy(self.game)
        player = self.ai
        job = {"done": False, "move": None}

        def work():
            try:
                move = player.choose_move(snapshot)
            except Exception:  # never let an AI bug freeze the game
                traceback.print_exc()
                move = None
            if move is None or not is_legal_move(backup, move):
                if move is not None:
                    print(f"AI returned an illegal move: {move!r}",
                          file=sys.stderr)
                row, col = random.choice(list(backup.legal_pawn_moves()))
                move = ("move", row, col)
            job["move"] = tuple(move)
            job["done"] = True

        self.ai_job = job
        threading.Thread(target=work, daemon=True).start()

    def _cancel_ai(self):
        self.ai_job = None

    # ----- drawing --------------------------------------------------------

    def _draw(self):
        self.screen.fill(COLORS["bg"])
        if self.in_menu:
            self.menu.draw(self.screen)
        else:
            headline, headline_color = self._headline()
            self.view.draw(self.screen, self.game, self.hints, self.preview)
            if self.winner is not None:
                draw_banner(self.screen, self.view.rect, headline,
                            "Reset or Menu to play again", self.fonts)
            self.panel.draw(
                self.screen, self.game, names=self.names,
                goals=GOALS[:len(self.game.pawns)], subtitle=self.subtitle,
                headline=headline, headline_color=headline_color,
                message=self.message, message_color=self.message_color,
                can_undo=self._can_undo(), can_redo=self.log.can_redo)
        pygame.display.flip()


def main():
    App().run()
