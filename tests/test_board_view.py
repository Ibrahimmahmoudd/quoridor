"""Tests for ui/board_view.py: geometry, hit-testing and drawing.

pygame runs headless (SDL dummy driver, set up in conftest.py).
"""
import pytest

pygame = pytest.importorskip("pygame")

from game.state import GameState  # noqa: E402
from ui.board_view import COLORS, PLAYER_COLORS, BoardView  # noqa: E402


@pytest.fixture
def view(pygame_session):
    return BoardView(9, 560, (30, 30))


# ----- geometry ------------------------------------------------------------

def test_board_fits_inside_the_requested_area(view):
    assert view.rect.topleft == (30, 30)
    assert view.rect.width == view.rect.height == view.board_px
    assert view.board_px <= 560


@pytest.mark.parametrize("size", [5, 7, 9, 11])
def test_every_board_size_fills_the_same_area(pygame_session, size):
    v = BoardView(size, 560)
    assert 500 < v.board_px <= 560


def test_cells_are_separated_by_one_groove(view):
    first = view.cell_rect(0, 0)
    assert view.cell_rect(0, 1).left - first.right == view.gap
    assert view.cell_rect(1, 0).top - first.bottom == view.gap


def test_last_cell_ends_at_the_board_edge(view):
    assert view.cell_rect(8, 8).bottomright == view.rect.bottomright


def test_horizontal_wall_lies_in_the_groove_below_its_row(view):
    wall, cell = view.wall_rect("H", 2, 3), view.cell_rect(2, 3)
    assert (wall.left, wall.top) == (cell.left, cell.bottom)
    assert (wall.width, wall.height) == (2 * view.cell + view.gap, view.gap)


def test_vertical_wall_lies_in_the_groove_right_of_its_column(view):
    wall, cell = view.wall_rect("V", 2, 3), view.cell_rect(2, 3)
    assert (wall.left, wall.top) == (cell.right, cell.top)
    assert (wall.width, wall.height) == (view.gap, 2 * view.cell + view.gap)


# ----- hit-testing ---------------------------------------------------------

def point_on_wall(view, orient, row, col, half=0):
    """A pixel inside the wall's groove, over its first (0) or second (1) cell."""
    rect = view.wall_rect(orient, row, col)
    offset = int(view.cell * 0.75)
    if orient == "H":
        x = rect.right - offset if half else rect.left + offset
        return (x, rect.centery)
    y = rect.bottom - offset if half else rect.top + offset
    return (rect.centerx, y)


def test_a_cell_is_reported_as_a_cell(view):
    assert view.hit_test(view.cell_rect(4, 5).center) == ("cell", 4, 5)


def test_points_outside_the_board_hit_nothing(view):
    assert view.hit_test((2, 2)) is None
    assert view.hit_test((view.rect.right + 5, view.rect.centery)) is None


@pytest.mark.parametrize("half", [0, 1])
def test_every_wall_is_found_from_either_half_of_its_groove(view, half):
    for orient in "HV":
        for row in range(8):
            for col in range(8):
                point = point_on_wall(view, orient, row, col, half)
                assert view.hit_test(point) == ("wall", orient, row, col)


def test_the_groove_crossing_follows_the_requested_orientation(view):
    corner = view.wall_rect("H", 3, 3).center
    assert view.hit_test(corner, "H") == ("wall", "H", 3, 3)
    assert view.hit_test(corner, "V") == ("wall", "V", 3, 3)


def test_walls_next_to_the_board_edge_are_clamped_inside(view):
    under_row_zero = view.oy + view.cell + 3
    assert view.hit_test((view.ox + 5, under_row_zero)) == ("wall", "H", 0, 0)
    assert (view.hit_test((view.rect.right - 5, under_row_zero))
            == ("wall", "H", 0, 7))


# ----- drawing -------------------------------------------------------------

@pytest.fixture
def surface(pygame_session):
    return pygame.Surface((620, 620))


def rgb(surface, pos):
    return tuple(surface.get_at(pos))[:3]


def drawn(view, surface, state=None, **kwargs):
    surface.fill(COLORS["bg"])
    view.draw(surface, state or GameState.new(), **kwargs)
    return surface


def test_empty_cells_use_the_cell_colour(view, surface):
    drawn(view, surface)
    assert rgb(surface, view.cell_rect(0, 0).center) == COLORS["cell"]
    assert rgb(surface, (5, 5)) == COLORS["bg"]          # outside the board


def test_walls_are_drawn_in_the_wall_colour(view, surface):
    state = GameState.new()
    state.walls.update({("H", 3, 3), ("V", 5, 5)})
    drawn(view, surface, state)
    assert rgb(surface, view.wall_rect("H", 3, 3).center) == COLORS["wall"]
    assert rgb(surface, view.wall_rect("V", 5, 5).center) == COLORS["wall"]


def test_pawns_use_their_player_colour(view, surface):
    drawn(view, surface)
    for player, (row, col) in enumerate(GameState.new().pawns):
        x, y = view.cell_rect(row, col).center
        below_label = (x, y + int(view.cell * 0.3))
        assert rgb(surface, below_label) == PLAYER_COLORS[player]


def test_a_white_ring_marks_the_player_to_move(view, surface):
    state = GameState.new()                      # player 0 to move
    drawn(view, surface, state)
    ring = int(view.cell * 0.36) + 1
    x0, y0 = view.cell_rect(*state.pawns[0]).center
    x1, y1 = view.cell_rect(*state.pawns[1]).center
    assert rgb(surface, (x0 + ring, y0)) == (255, 255, 255)
    assert rgb(surface, (x1 + ring, y1)) == COLORS["cell"]


def test_hints_tint_the_reachable_cells(view, surface):
    drawn(view, surface, hints=[(7, 4)])
    tinted = rgb(surface, view.cell_rect(7, 4).move(8, 8).topleft)
    plain = rgb(surface, view.cell_rect(7, 5).move(8, 8).topleft)
    assert plain == COLORS["cell"]
    assert tinted != plain and tinted[1] > tinted[0]        # greenish


@pytest.mark.parametrize("legal, dominant_channel", [(True, 1), (False, 0)])
def test_wall_preview_is_green_when_legal_and_red_when_not(
        view, surface, legal, dominant_channel):
    drawn(view, surface, preview=("H", 4, 2, legal))
    colour = rgb(surface, view.wall_rect("H", 4, 2).center)
    assert colour.index(max(colour)) == dominant_channel


def test_smaller_boards_draw_too(pygame_session, surface):
    view, state = BoardView(5, 400, (10, 10)), GameState.new(5, 3)
    surface.fill(COLORS["bg"])
    view.draw(surface, state)
    x, y = view.cell_rect(*state.pawns[0]).center
    assert rgb(surface, (x, y + int(view.cell * 0.3))) == PLAYER_COLORS[0]


def test_four_player_pawns_each_get_their_own_colour(view, surface):
    state = GameState.new(9, None, 4)
    drawn(view, surface, state)
    seen = set()
    for player, (row, col) in enumerate(state.pawns):
        x, y = view.cell_rect(row, col).center
        colour = rgb(surface, (x, y + int(view.cell * 0.3)))
        assert colour == PLAYER_COLORS[player]
        seen.add(colour)
    assert len(seen) == 4
