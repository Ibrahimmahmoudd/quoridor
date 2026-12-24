"""Tests for ui/app.py: game flow, input handling, undo/redo, save/load and the AI turn.

pygame runs headless (SDL dummy driver, set up in conftest.py). The computer
player is replaced by small scripted fakes, so most tests do not need the real
ai package; one test at the end runs the real one.
"""
import sys
import time
import types

import pytest

pygame = pytest.importorskip("pygame")

import ui.app as app_module  # noqa: E402
from game.state import GameState  # noqa: E402
from persistence.save_load import save_game  # noqa: E402
from ui.app import HARD_SECONDS, App  # noqa: E402
from ui.menus import MODE_4P, MODE_HVC, MODE_HVH, GameConfig  # noqa: E402


def click(app, pos, button=1):
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button)
    app._handle_game_event(event)


def press(app, key):
    app._handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=key))


def cell_pos(app, row, col):
    return app.view.cell_rect(row, col).center


def groove_pos(app, orient, row, col):
    """A pixel that hit-tests to exactly this wall."""
    rect = app.view.wall_rect(orient, row, col)
    offset = int(app.view.cell * 0.75)
    if orient == "H":
        return (rect.left + offset, rect.centery)
    return (rect.centerx, rect.top + offset)


def played(app):
    """The moves in the history, without the players."""
    return list(app.log.moves)


@pytest.fixture
def app(pygame_session):
    return App()


@pytest.fixture
def hvh_app(app):
    """An app with a Human vs Human game already started."""
    app.start_game(GameConfig(MODE_HVH, "medium", 0, 9, None))
    return app


@pytest.fixture
def four_app(app):
    app.start_game(GameConfig(MODE_4P, "medium", 0, 9, None))
    return app


@pytest.fixture
def save_path(tmp_path, monkeypatch):
    """Send Save / Load to a temporary file, never the real working folder."""
    path = str(tmp_path / "save.json")
    monkeypatch.setattr(app_module, "SAVE_PATH", path)
    return path


# ----- human flow ----------------------------------------------------------

def test_start_button_leaves_the_menu(app):
    assert app.in_menu
    app.menu.mode = MODE_HVH
    start = app.menu.start_btn.rect.center
    app._handle_menu_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=start, button=1))
    assert not app.in_menu and app.game is not None


def test_hints_are_the_legal_pawn_moves(hvh_app):
    assert hvh_app.hints == {(7, 4), (8, 3), (8, 5)}


def test_clicking_a_hint_moves_the_pawn_and_passes_the_turn(hvh_app):
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    assert hvh_app.game.pawns[0] == (7, 4)
    assert hvh_app.game.current == 1
    assert played(hvh_app) == [("move", 7, 4)]
    assert hvh_app.hints == {(1, 4), (0, 3), (0, 5)}


def test_clicking_a_square_that_is_not_a_hint_is_rejected(hvh_app):
    click(hvh_app, cell_pos(hvh_app, 0, 0))
    assert "Invalid move" in hvh_app.message
    assert played(hvh_app) == []


def test_a_legal_wall_is_placed_and_costs_a_wall(hvh_app):
    click(hvh_app, groove_pos(hvh_app, "H", 4, 2))
    assert ("H", 4, 2) in hvh_app.game.walls
    assert hvh_app.game.walls_left == [9, 10]
    assert hvh_app.game.current == 1


def test_an_overlapping_wall_is_rejected_with_a_message(hvh_app):
    click(hvh_app, groove_pos(hvh_app, "H", 4, 2))
    click(hvh_app, groove_pos(hvh_app, "H", 4, 2))
    assert "Illegal wall" in hvh_app.message
    assert len(played(hvh_app)) == 1


def test_a_wall_is_rejected_when_none_are_left(hvh_app):
    hvh_app.game.walls_left[0] = 0
    click(hvh_app, groove_pos(hvh_app, "H", 4, 2))
    assert "no walls left" in hvh_app.message
    assert played(hvh_app) == []


def test_wall_preview_is_green_when_legal_and_red_when_not(hvh_app):
    click(hvh_app, groove_pos(hvh_app, "H", 4, 2))
    hvh_app._update_preview(groove_pos(hvh_app, "H", 4, 2))
    assert hvh_app.preview == ("H", 4, 2, False)             # already built
    hvh_app._update_preview(groove_pos(hvh_app, "V", 1, 6))
    assert hvh_app.preview == ("V", 1, 6, True)
    hvh_app._update_preview(cell_pos(hvh_app, 3, 3))
    assert hvh_app.preview is None


def test_right_click_and_space_flip_the_corner_orientation(hvh_app):
    assert hvh_app.junction_orient == "H"
    click(hvh_app, (1, 1), button=3)
    assert hvh_app.junction_orient == "V"
    press(hvh_app, pygame.K_SPACE)
    assert hvh_app.junction_orient == "H"


def test_the_corner_orientation_decides_which_wall_a_corner_click_places(
        hvh_app):
    click(hvh_app, hvh_app.view.wall_rect("H", 3, 3).center)
    assert ("H", 3, 3) in hvh_app.game.walls
    press(hvh_app, pygame.K_SPACE)
    click(hvh_app, hvh_app.view.wall_rect("H", 5, 5).center)
    assert ("V", 5, 5) in hvh_app.game.walls


def test_undo_and_redo_one_move_in_human_vs_human(hvh_app):
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    click(hvh_app, cell_pos(hvh_app, 1, 4))
    press(hvh_app, pygame.K_z)
    assert played(hvh_app) == [("move", 7, 4)]
    assert hvh_app.game.current == 1 and hvh_app.game.pawns[1] == (0, 4)
    assert hvh_app.log.can_redo
    press(hvh_app, pygame.K_y)
    assert len(played(hvh_app)) == 2 and hvh_app.game.current == 0


def test_undo_restores_a_placed_wall(hvh_app):
    click(hvh_app, groove_pos(hvh_app, "H", 4, 2))
    press(hvh_app, pygame.K_z)
    assert hvh_app.game.walls == set() and hvh_app.game.blocked == set()
    assert hvh_app.game.walls_left == [10, 10]


def test_nothing_to_undo_or_redo_at_the_start(hvh_app):
    press(hvh_app, pygame.K_z)
    assert "Nothing to undo" in hvh_app.message
    press(hvh_app, pygame.K_y)
    assert "Nothing to redo" in hvh_app.message


def test_a_new_move_clears_the_redo_list(hvh_app):
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    press(hvh_app, pygame.K_z)
    assert hvh_app.log.can_redo
    click(hvh_app, cell_pos(hvh_app, 8, 3))
    assert not hvh_app.log.can_redo


def test_reset_starts_a_fresh_game(hvh_app):
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    click(hvh_app, groove_pos(hvh_app, "H", 4, 2))
    press(hvh_app, pygame.K_n)
    assert played(hvh_app) == [] and hvh_app.game.walls == set()
    assert hvh_app.game.pawns == [(8, 4), (0, 4)]
    assert hvh_app.game.walls_left == [10, 10]


def test_escape_returns_to_the_menu(hvh_app):
    press(hvh_app, pygame.K_ESCAPE)
    assert hvh_app.in_menu


def test_side_panel_buttons_drive_the_game(hvh_app):
    buttons = dict(hvh_app.panel.buttons)
    hvh_app._draw()                    # drawing enables or disables the buttons
    click(hvh_app, buttons["undo"].rect.center)
    assert hvh_app.message == ""       # disabled at the start: nothing happens
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    hvh_app._draw()
    click(hvh_app, buttons["undo"].rect.center)
    assert played(hvh_app) == []


def test_reaching_the_goal_row_ends_the_game(hvh_app):
    hvh_app.game.pawns = [(1, 4), (0, 0)]
    hvh_app._after_change()
    click(hvh_app, cell_pos(hvh_app, 0, 4))
    assert hvh_app.winner == 0 and hvh_app.hints == set()
    assert hvh_app._headline()[0] == "Player 1 wins!"
    click(hvh_app, cell_pos(hvh_app, 5, 5))           # input is ignored now
    assert len(played(hvh_app)) == 1
    press(hvh_app, pygame.K_z)                          # but undo still works
    assert hvh_app.winner is None


def test_every_screen_can_be_drawn(app):
    app._draw()                                         # main menu
    app.start_game(GameConfig(MODE_HVH, "medium", 0, 9, None))
    app._draw()                                         # game
    app.game.pawns = [(1, 4), (0, 0)]
    app._after_change()
    click(app, cell_pos(app, 0, 4))
    app._draw()                                         # winner banner


# ----- board size and wall count chosen in the menu --------------------------

@pytest.mark.parametrize("size", [5, 7, 11])
def test_a_custom_board_size_is_used(app, size):
    app.start_game(GameConfig(MODE_HVH, "medium", 0, size, None))
    assert app.game.size == app.view.size == size
    assert app.game.pawns == [(size - 1, size // 2), (0, size // 2)]
    assert "x" in app.subtitle                       # e.g. "... - 7x7"
    app._draw()


@pytest.mark.parametrize("walls", [5, 15])
def test_a_custom_wall_count_is_used(app, walls):
    app.start_game(GameConfig(MODE_HVH, "medium", 0, 9, walls))
    assert app.game.walls_left == [walls, walls]
    assert app.game.starting_walls == walls
    app._draw()


def test_a_custom_game_survives_reset(app):
    app.start_game(GameConfig(MODE_HVH, "medium", 0, 7, 5))
    click(app, cell_pos(app, 5, 3))
    press(app, pygame.K_n)
    assert app.game.size == 7 and app.game.walls_left == [5, 5]
    assert played(app) == []


def test_the_default_wall_stock_depends_on_the_player_count(app):
    app.start_game(GameConfig(MODE_HVH, "medium", 0, 9, None))
    assert app.game.walls_left == [10, 10]
    app.start_game(GameConfig(MODE_4P, "medium", 0, 9, None))
    assert app.game.walls_left == [5, 5, 5, 5]


# ----- four players ----------------------------------------------------------

def test_a_four_player_game_has_four_named_pawns(four_app):
    assert len(four_app.game.pawns) == 4
    assert four_app.names == ["Player 1", "Player 2", "Player 3", "Player 4"]
    assert four_app.ai is None
    four_app._draw()


def test_four_player_turns_go_round_the_table(four_app):
    first = four_app.game.pawns[0]
    row, col = sorted(four_app.hints)[0]
    click(four_app, cell_pos(four_app, row, col))
    assert four_app.game.pawns[0] != first
    assert four_app.game.current == 1
    assert four_app._headline()[0] == "Player 2's turn"
    for expected in (2, 3, 0):
        row, col = sorted(four_app.hints)[0]
        click(four_app, cell_pos(four_app, row, col))
        assert four_app.game.current == expected
    assert len(played(four_app)) == 4


def test_undo_wraps_back_round_the_table(four_app):
    for _ in range(5):
        row, col = sorted(four_app.hints)[0]
        click(four_app, cell_pos(four_app, row, col))
    assert four_app.game.current == 1
    for expected in (0, 3, 2, 1, 0):
        press(four_app, pygame.K_z)
        assert four_app.game.current == expected
    assert played(four_app) == []
    assert four_app.game.pawns == GameState.new(9, None, 4).pawns


def test_a_player_reaching_their_own_goal_edge_wins_a_four_player_game(four_app):
    state = four_app.game
    state.pawns = [(7, 0), (1, 8), (4, 7), (4, 1)]
    state.current = 3                                   # left player, goal: left edge
    four_app._after_change()
    click(four_app, cell_pos(four_app, 4, 0))
    assert four_app.winner == 3
    assert four_app._headline()[0] == "Player 4 wins!"
    four_app._draw()


# ----- save and load -----------------------------------------------------------

def test_save_then_load_brings_the_game_back(hvh_app, save_path):
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    click(hvh_app, groove_pos(hvh_app, "H", 4, 2))
    saved = hvh_app.game.key()
    press(hvh_app, pygame.K_s)
    assert "saved" in hvh_app.message.lower()
    press(hvh_app, pygame.K_n)
    assert hvh_app.game.key() != saved
    press(hvh_app, pygame.K_l)
    assert hvh_app.game.key() == saved
    assert "loaded" in hvh_app.message.lower()


def test_a_loaded_game_starts_a_fresh_undo_history(hvh_app, save_path):
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    press(hvh_app, pygame.K_s)
    press(hvh_app, pygame.K_l)
    assert played(hvh_app) == [] and not hvh_app.log.can_undo
    press(hvh_app, pygame.K_z)
    assert "Nothing to undo" in hvh_app.message
    assert hvh_app.game.pawns[0] == (7, 4)             # the loaded position stays


def test_the_panel_buttons_save_and_load(hvh_app, save_path):
    buttons = dict(hvh_app.panel.buttons)
    click(hvh_app, buttons["save"].rect.center)
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    click(hvh_app, buttons["load"].rect.center)
    assert hvh_app.game.pawns[0] == (8, 4)


def test_loading_without_a_save_file_says_so(hvh_app, save_path):
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    press(hvh_app, pygame.K_l)
    assert "No saved game" in hvh_app.message
    assert hvh_app.game.pawns[0] == (7, 4)             # the game goes on


@pytest.mark.parametrize("content", [
    "this is not json", "[1, 2, 3]", "{}", '{"version": 1}', ""])
def test_loading_a_broken_file_keeps_the_current_game(hvh_app, save_path, content):
    click(hvh_app, cell_pos(hvh_app, 7, 4))
    with open(save_path, "w") as handle:
        handle.write(content)
    press(hvh_app, pygame.K_l)
    assert "Could not load" in hvh_app.message
    assert hvh_app.game.pawns[0] == (7, 4)
    assert len(played(hvh_app)) == 1                   # history untouched


def test_saving_to_an_unwritable_place_is_reported(hvh_app, tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SAVE_PATH", str(tmp_path / "no" / "dir" / "s.json"))
    press(hvh_app, pygame.K_s)
    assert "Could not save" in hvh_app.message


def test_loading_a_four_player_save_switches_to_four_player_mode(
        hvh_app, save_path):
    save_game(GameState.new(9, None, 4), save_path)
    press(hvh_app, pygame.K_l)
    assert hvh_app.config.mode == MODE_4P
    assert len(hvh_app.game.pawns) == 4
    assert hvh_app.names == ["Player 1", "Player 2", "Player 3", "Player 4"]
    hvh_app._draw()


def test_loading_a_two_player_save_from_a_four_player_game_works(
        four_app, save_path):
    save_game(GameState.new(9, None, 2), save_path)
    press(four_app, pygame.K_l)
    assert four_app.config.mode == MODE_HVH
    assert len(four_app.game.pawns) == 2
    four_app._draw()


def test_loading_a_different_board_size_rebuilds_the_view(hvh_app, save_path):
    save_game(GameState.new(7, 5), save_path)
    press(hvh_app, pygame.K_l)
    assert hvh_app.game.size == hvh_app.view.size == 7
    assert hvh_app.config.size == 7 and hvh_app.config.walls == 5
    assert hvh_app.game.walls_left == [5, 5]
    hvh_app._draw()
    click(hvh_app, cell_pos(hvh_app, 5, 3))             # clicks use the new geometry
    assert hvh_app.game.pawns[0] == (5, 3)


def test_reset_after_a_load_keeps_the_loaded_size_and_walls(hvh_app, save_path):
    save_game(GameState.new(5, 3), save_path)
    press(hvh_app, pygame.K_l)
    press(hvh_app, pygame.K_n)
    assert hvh_app.game.size == 5 and hvh_app.game.walls_left == [3, 3]


def test_loading_a_finished_game_shows_the_winner(hvh_app, save_path):
    state = GameState.new()
    state.pawns = [(0, 4), (0, 0)]
    save_game(state, save_path)
    press(hvh_app, pygame.K_l)
    assert hvh_app.winner == 0 and hvh_app.hints == set()
    hvh_app._draw()


def test_loading_in_a_computer_game_gives_the_move_to_the_right_side(
        app, fake_ai_factory, save_path):
    fake_ai_factory(("move", 1, 4))
    app.start_game(GameConfig(MODE_HVC, "medium", 0, 9, None))
    state = GameState.new()
    state.current = 1                                  # the computer is to move
    save_game(state, save_path)
    press(app, pygame.K_l)
    assert app.config.mode == MODE_HVC
    assert wait_for_reply(app)
    assert app.game.pawns[1] == (1, 4)


# ----- computer player -----------------------------------------------------

class Scripted:
    """A fake AI: waits `delay` seconds, then returns `move` or raises."""

    def __init__(self, move=None, delay=0.0, error=None):
        self.move, self.delay, self.error = move, delay, error
        self.seen = []

    def choose_move(self, state):
        self.seen.append(state)
        time.sleep(self.delay)
        if self.error:
            raise self.error
        return self.move


class Scribbler:
    """Changes the position it is given, like a search does, then answers."""

    def choose_move(self, state):
        state.apply(("move", 1, 3))
        time.sleep(0.1)
        return ("move", 1, 4)


@pytest.fixture
def fake_ai(monkeypatch):
    """Stands in for the `ai` package, with the three functions the GUI calls.

    Every level runs module.player.choose_move; module.calls records which
    function was used (and the time limit the Hard level was given).
    """
    module = types.ModuleType("ai")
    module.player = None
    module.calls = []

    def easy_move(state):
        module.calls.append(("easy",))
        return module.player.choose_move(state)

    def medium_move(state):
        module.calls.append(("medium",))
        return module.player.choose_move(state)

    def hard_move(state, seconds=2.0):
        module.calls.append(("hard", seconds))
        return module.player.choose_move(state)

    module.easy_move, module.medium_move, module.hard_move = (
        easy_move, medium_move, hard_move)
    monkeypatch.setitem(sys.modules, "ai", module)
    return module


@pytest.fixture
def fake_ai_factory(fake_ai):
    def make(move=None, **kwargs):
        fake_ai.player = Scripted(move, **kwargs)
        return fake_ai
    return make


def start_vs_computer(app, human_player=0, level="medium"):
    app.start_game(GameConfig(MODE_HVC, level, human_player, 9, None))


def wait_for_reply(app, timeout=3.0):
    """Run frames until the computer has moved and it is the human's turn."""
    end = time.time() + timeout
    while time.time() < end:
        app._update()
        if app.ai_job is None and app._is_human_turn():
            return True
        time.sleep(0.01)
    return False


def test_the_computer_replies_after_the_human_moves(app, fake_ai):
    fake_ai.player = Scripted(("move", 1, 4), delay=0.05)
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    app._update()
    assert app._headline()[0] == "Computer is thinking..."
    assert wait_for_reply(app)
    assert app.game.pawns[1] == (1, 4)
    assert played(app)[-1] == ("move", 1, 4)


def test_the_computer_can_place_walls(app, fake_ai):
    fake_ai.player = Scripted(("wall", "H", 6, 3))
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    assert wait_for_reply(app)
    assert ("H", 6, 3) in app.game.walls and app.game.walls_left == [10, 9]


def test_the_computer_opens_when_the_human_plays_second(app, fake_ai):
    fake_ai.player = Scripted(("move", 7, 4))
    start_vs_computer(app, human_player=1)
    assert wait_for_reply(app)
    assert played(app) == [("move", 7, 4)] and app.game.current == 1


@pytest.mark.parametrize("level, expected", [
    ("easy", ("easy",)),
    ("medium", ("medium",)),
    ("hard", ("hard", HARD_SECONDS)),
])
def test_each_level_calls_its_own_ai_function(app, fake_ai, level, expected):
    fake_ai.player = Scripted(("move", 1, 4))
    start_vs_computer(app, level=level)
    click(app, cell_pos(app, 7, 4))
    assert wait_for_reply(app)
    assert fake_ai.calls == [expected]


def test_the_hard_level_gets_the_two_second_limit_of_the_spec():
    assert HARD_SECONDS == 2.0


def test_a_crashing_ai_is_replaced_by_a_legal_pawn_move(app, fake_ai):
    fake_ai.player = Scripted(error=RuntimeError("boom"))
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    assert wait_for_reply(app)
    assert app.game.pawns[1] in {(1, 4), (0, 3), (0, 5)}


@pytest.mark.parametrize("bad_move", [
    None, (), ("move", 5, 5), ("wall", "H", 9, 9), ("jump", 1, 1)])
def test_an_illegal_ai_move_is_replaced_by_a_legal_pawn_move(
        app, fake_ai, bad_move):
    fake_ai.player = Scripted(bad_move)
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    assert wait_for_reply(app)
    move = played(app)[-1]
    assert move[0] == "move"
    assert (move[1], move[2]) in {(1, 4), (0, 3), (0, 5)}


def test_the_ai_works_on_a_copy_of_the_game(app, fake_ai):
    fake_ai.player = Scribbler()
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    app._update()
    time.sleep(0.03)                      # the AI is now scribbling on its copy
    assert app.game.pawns[1] == (0, 4)
    assert wait_for_reply(app)
    assert app.game.pawns[1] == (1, 4)


def test_the_human_cannot_move_while_the_computer_is_thinking(app, fake_ai):
    fake_ai.player = Scripted(("move", 1, 4), delay=0.2)
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    app._update()
    click(app, cell_pos(app, 8, 3))
    assert len(played(app)) == 1
    assert wait_for_reply(app)


def test_reset_discards_a_pending_computer_move(app, fake_ai):
    fake_ai.player = Scripted(("move", 1, 4), delay=0.2)
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    app._update()
    press(app, pygame.K_n)
    time.sleep(0.4)
    app._update()
    assert played(app) == [] and app.game.pawns == [(8, 4), (0, 4)]


def test_loading_discards_a_pending_computer_move(app, fake_ai, save_path):
    fake_ai.player = Scripted(("move", 1, 4), delay=0.2)
    start_vs_computer(app)
    save_game(GameState.new(), save_path)
    click(app, cell_pos(app, 7, 4))
    app._update()
    assert app.ai_job is not None                      # it is thinking
    press(app, pygame.K_l)
    assert app.ai_job is None                          # the old job was dropped
    time.sleep(0.4)
    app._update()
    assert app.game.pawns == [(8, 4), (0, 4)]
    assert played(app) == []


def test_leaving_for_the_menu_discards_a_pending_computer_move(app, fake_ai):
    fake_ai.player = Scripted(("move", 1, 4), delay=0.1)
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    app._update()
    press(app, pygame.K_ESCAPE)
    assert app.in_menu and app.ai_job is None


def test_undo_takes_back_the_human_move_and_the_reply(app, fake_ai):
    fake_ai.player = Scripted(("move", 1, 4))
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    assert wait_for_reply(app)
    press(app, pygame.K_z)
    assert played(app) == [] and app.game.current == 0
    assert app.game.pawns == [(8, 4), (0, 4)]
    press(app, pygame.K_y)
    assert len(played(app)) == 2 and app.game.current == 0
    assert app.hints                                  # the human is up again


def test_undo_while_the_computer_is_thinking_takes_back_the_human_move(
        app, fake_ai):
    fake_ai.player = Scripted(("move", 1, 4), delay=0.3)
    start_vs_computer(app)
    click(app, cell_pos(app, 7, 4))
    app._update()                                      # the AI starts thinking
    press(app, pygame.K_z)
    assert played(app) == [] and app.ai_job is None
    time.sleep(0.5)
    app._update()
    assert app.game.pawns == [(8, 4), (0, 4)]          # its late answer was dropped


def test_undo_is_not_offered_before_the_human_has_moved(app, fake_ai):
    fake_ai.player = Scripted(("move", 7, 4))
    start_vs_computer(app, human_player=1)
    assert wait_for_reply(app)
    assert not app._can_undo()
    press(app, pygame.K_z)
    assert len(played(app)) == 1 and "Nothing to undo" in app.message


def test_undo_works_for_a_human_playing_second(app, fake_ai):
    fake_ai.player = Scripted(("move", 7, 4))
    start_vs_computer(app, human_player=1)
    assert wait_for_reply(app)
    fake_ai.player = Scripted(("move", 6, 4))
    click(app, cell_pos(app, 1, 4))
    assert wait_for_reply(app)
    assert len(played(app)) == 3
    press(app, pygame.K_z)
    assert played(app) == [("move", 7, 4)]            # the computer's opening stays
    assert app._is_human_turn()


# ----- the real ai package -----------------------------------------------------

@pytest.mark.parametrize("level, timeout", [("easy", 5), ("medium", 10), ("hard", 10)])
def test_the_real_computer_player_answers_at_every_level(app, level, timeout):
    """Uses the actual ai package: it must export easy_move/medium_move/hard_move."""
    pytest.importorskip("ai")
    start_vs_computer(app, level=level)
    click(app, cell_pos(app, 7, 4))
    assert wait_for_reply(app, timeout=timeout)
    assert len(played(app)) == 2
    assert app.game.current == 0
