"""Tests for ui/menus.py: main menu, in-game side panel and winner banner.

pygame runs headless (SDL dummy driver, set up in conftest.py).
"""
import pytest

pygame = pytest.importorskip("pygame")

from game.state import GameState  # noqa: E402
from ui.menus import (BOARD_SIZES, DEFAULT_SIZE, DEFAULT_WALLS, GOALS,  # noqa: E402
                      MODE_4P, MODE_HVC, MODE_HVH, WALL_CHOICES, GameConfig,
                      MainMenu, SidePanel, draw_banner, make_fonts,
                      player_count, wrap_text)

WINDOW = (950, 660)
DEFAULT_CONFIG = GameConfig(MODE_HVC, "medium", 0, DEFAULT_SIZE, DEFAULT_WALLS)


@pytest.fixture
def fonts(pygame_session):
    return make_fonts()


@pytest.fixture
def surface(pygame_session):
    return pygame.Surface(WINDOW)


def click(widget, pos, button=1):
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button)
    return widget.handle_event(event)


# ----- helpers -------------------------------------------------------------

def test_player_count_is_four_only_in_the_four_player_mode():
    assert player_count(MODE_4P) == 4
    assert player_count(MODE_HVH) == player_count(MODE_HVC) == 2


def test_there_is_a_goal_label_for_every_possible_player():
    assert len(GOALS) == 4


def test_wrap_text_keeps_every_line_within_the_width(fonts):
    text = "Illegal wall: it overlaps or crosses another wall or blocks a path"
    lines = wrap_text(text, fonts["small"], 200)
    assert len(lines) > 1
    assert all(fonts["small"].size(line)[0] <= 200 for line in lines)
    assert " ".join(lines) == text


def test_wrap_text_keeps_a_word_that_is_too_long_on_its_own_line(fonts):
    assert wrap_text("supercalifragilistic", fonts["small"], 20) == [
        "supercalifragilistic"]


def test_wrap_text_of_nothing_is_nothing(fonts):
    assert wrap_text("", fonts["small"], 200) == []


# ----- main menu -----------------------------------------------------------

@pytest.fixture
def menu(fonts):
    return MainMenu(WINDOW, fonts)


def test_start_button_returns_the_default_choices(menu):
    assert click(menu, menu.start_btn.rect.center) == DEFAULT_CONFIG


def test_the_default_is_a_standard_nine_by_nine_game_with_default_walls():
    assert DEFAULT_SIZE == 9 and DEFAULT_WALLS is None


def test_enter_starts_the_game_too(menu):
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
    assert menu.handle_event(event) == DEFAULT_CONFIG


def test_choices_are_remembered_until_start(menu):
    assert click(menu, dict(menu.level_btns)["hard"].rect.center) is None
    assert click(menu, dict(menu.side_btns)[1].rect.center) is None
    assert click(menu, dict(menu.size_btns)[7].rect.center) is None
    assert click(menu, dict(menu.wall_btns)[15].rect.center) is None
    config = click(menu, menu.start_btn.rect.center)
    assert config == GameConfig(MODE_HVC, "hard", 1, 7, 15)


def test_every_size_and_wall_choice_has_a_button(menu):
    assert [value for value, _ in menu.size_btns] == list(BOARD_SIZES)
    assert [value for value, _ in menu.wall_btns] == list(WALL_CHOICES)


def test_the_four_player_mode_can_be_chosen(menu):
    click(menu, dict(menu.mode_btns)[MODE_4P].rect.center)
    config = click(menu, menu.start_btn.rect.center)
    assert config.mode == MODE_4P


def test_going_back_to_default_walls_works(menu):
    click(menu, dict(menu.wall_btns)[5].rect.center)
    click(menu, dict(menu.wall_btns)[None].rect.center)
    assert click(menu, menu.start_btn.rect.center).walls is None


@pytest.mark.parametrize("mode", [MODE_HVH, MODE_4P])
def test_level_and_side_are_ignored_without_a_computer(menu, surface, mode):
    click(menu, dict(menu.mode_btns)[mode].rect.center)
    menu.draw(surface)                        # drawing greys those buttons out
    click(menu, dict(menu.level_btns)["hard"].rect.center)
    click(menu, dict(menu.side_btns)[1].rect.center)
    config = click(menu, menu.start_btn.rect.center)
    assert (config.level, config.human_player) == ("medium", 0)


def test_size_and_walls_stay_available_in_every_mode(menu, surface):
    for mode in (MODE_HVH, MODE_HVC, MODE_4P):
        click(menu, dict(menu.mode_btns)[mode].rect.center)
        menu.draw(surface)
        assert all(btn.enabled for _, btn in menu.size_btns + menu.wall_btns)


def test_only_the_left_mouse_button_counts(menu):
    assert click(menu, menu.start_btn.rect.center, button=3) is None


def test_drawing_marks_the_selected_buttons(menu, surface):
    menu.draw(surface)
    assert dict(menu.mode_btns)[MODE_HVC].selected
    assert not dict(menu.mode_btns)[MODE_HVH].selected
    assert dict(menu.level_btns)["medium"].selected
    assert dict(menu.size_btns)[9].selected
    assert dict(menu.wall_btns)[None].selected


def test_no_two_buttons_overlap_and_all_fit_the_window(menu):
    rects = [btn.rect for row in menu.rows for _, btn in row[3]]
    rects.append(menu.start_btn.rect)
    window = pygame.Rect(0, 0, *WINDOW)
    assert all(window.contains(r) for r in rects)
    for i, a in enumerate(rects):
        assert not any(a.colliderect(b) for b in rects[i + 1:])


# ----- side panel and banner -----------------------------------------------

@pytest.fixture
def panel(fonts):
    return SidePanel(pygame.Rect(650, 30, 270, 600), fonts)


def draw_panel(panel, surface, state, **overrides):
    players = len(state.pawns)
    args = dict(names=["You", "Computer"] if players == 2
                else [f"Player {i + 1}" for i in range(players)],
                goals=GOALS[:players], subtitle="Human vs Computer",
                headline="Your turn", headline_color=(66, 135, 245),
                message="", message_color=(160, 164, 176),
                can_undo=True, can_redo=True)
    args.update(overrides)
    panel.draw(surface, state, **args)


def test_the_panel_offers_save_load_undo_redo_reset_and_menu(panel):
    assert [action for action, _ in panel.buttons] == [
        "save", "load", "undo", "redo", "reset", "menu"]


def test_each_panel_button_returns_its_action(panel, surface):
    draw_panel(panel, surface, GameState.new())
    for action, button in panel.buttons:
        assert click(panel, button.rect.center) == action


def test_panel_buttons_do_not_overlap_each_other(panel):
    rects = [button.rect for _, button in panel.buttons]
    for i, a in enumerate(rects):
        assert not any(a.colliderect(b) for b in rects[i + 1:])
        assert panel.rect.contains(a)


def test_disabled_buttons_do_nothing(panel, surface):
    draw_panel(panel, surface, GameState.new(), can_undo=False, can_redo=False)
    buttons = dict(panel.buttons)
    assert click(panel, buttons["undo"].rect.center) is None
    assert click(panel, buttons["redo"].rect.center) is None
    assert click(panel, buttons["reset"].rect.center) == "reset"
    assert click(panel, buttons["save"].rect.center) == "save"


def test_clicks_that_miss_the_buttons_do_nothing(panel, surface):
    draw_panel(panel, surface, GameState.new())
    assert click(panel, (5, 5)) is None
    assert click(panel, dict(panel.buttons)["menu"].rect.center, button=3) is None


@pytest.mark.parametrize("walls_left", [0, 1, 10, 15])
def test_panel_draws_any_wall_count(panel, surface, walls_left):
    state = GameState.new()
    state.walls_left = [walls_left, walls_left]
    draw_panel(panel, surface, state,
               message="Illegal wall: it would block a player's path.")


def test_panel_draws_four_player_cards_above_the_buttons(panel, surface):
    """With four cards, the message and help text must not run into the buttons."""
    state = GameState.new(9, None, 4)
    surface.fill((0, 0, 0))
    draw_panel(panel, surface, state, message="That move is not allowed.")
    top_button = min(btn.rect.top for _, btn in panel.buttons)
    # Everything the panel draws as text sits above the first button row.
    band = pygame.Rect(panel.rect.x, top_button - 6, panel.rect.w, 4)
    assert all(surface.get_at((x, y))[:3] == (0, 0, 0)
               for x in range(band.left, band.right)
               for y in range(band.top, band.bottom))


def test_the_banner_dims_everything_around_it(fonts, surface):
    surface.fill((200, 200, 200))
    area = pygame.Rect(0, 0, 300, 300)
    draw_banner(surface, area, "You win!", "Reset or Menu to play again", fonts)
    assert surface.get_at((2, 2))[0] < 200                   # dimmed corner
    assert surface.get_at((400, 400))[:3] == (200, 200, 200)  # outside the area
