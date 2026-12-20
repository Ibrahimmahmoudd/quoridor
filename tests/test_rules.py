"""Tests for game/rules.py: wall geometry, pawn moves, wall legality."""
import random

import pytest

from game import pathfinding, rules
from game.state import GameState

SIZE = 9
ALL_ANCHORS = [(o, r, c) for o in "HV"
               for r in range(SIZE - 1) for c in range(SIZE - 1)]


# ----- wall_edges -------------------------------------------------------------

def test_horizontal_wall_edges():
    assert rules.wall_edges("H", 3, 4) == {
        (3, 4, 4, 4), (4, 4, 3, 4), (3, 5, 4, 5), (4, 5, 3, 5)}


def test_vertical_wall_edges():
    assert rules.wall_edges("V", 3, 4) == {
        (3, 4, 3, 5), (3, 5, 3, 4), (4, 4, 4, 5), (4, 5, 4, 4)}


def test_wall_edges_rejects_unknown_orientation():
    with pytest.raises(ValueError):
        rules.wall_edges("X", 1, 1)


# ----- pawn moves -------------------------------------------------------------

def test_moves_from_the_start_squares(make_state):
    s = make_state()
    assert set(rules.pawn_moves(s, 0)) == {(7, 4), (8, 3), (8, 5)}
    assert set(rules.pawn_moves(s, 1)) == {(1, 4), (0, 3), (0, 5)}


def test_corner_has_two_moves(make_state):
    s = make_state(pawns=[(0, 0), (8, 8)])
    assert set(rules.pawn_moves(s, 0)) == {(1, 0), (0, 1)}


def test_horizontal_wall_blocks_the_step_up(make_state):
    s = make_state(walls=[("H", 7, 4)])      # covers columns 4 and 5
    assert set(rules.pawn_moves(s)) == {(8, 3), (8, 5)}


def test_vertical_wall_blocks_the_step_sideways(make_state):
    s = make_state(walls=[("V", 7, 4)])      # between columns 4 and 5
    assert set(rules.pawn_moves(s)) == {(7, 4), (8, 3)}


def test_straight_jump_over_adjacent_opponent(make_state):
    s = make_state(pawns=[(5, 4), (4, 4)])
    moves = set(rules.pawn_moves(s))
    assert moves == {(3, 4), (5, 3), (5, 5), (6, 4)}
    assert (4, 4) not in moves               # cannot land on the opponent


def test_second_player_can_jump_too(make_state):
    s = make_state(pawns=[(5, 4), (4, 4)], current=1)
    assert set(rules.pawn_moves(s)) == {(6, 4), (3, 4), (4, 3), (4, 5)}


def test_diagonal_when_a_wall_blocks_the_straight_jump(make_state):
    s = make_state(pawns=[(5, 4), (4, 4)], walls=[("H", 3, 3)])
    moves = set(rules.pawn_moves(s))
    assert moves == {(5, 3), (5, 5), (6, 4), (4, 3), (4, 5)}
    assert (3, 4) not in moves


def test_diagonal_when_the_board_edge_blocks_the_straight_jump(make_state):
    s = make_state(pawns=[(1, 4), (0, 4)])
    assert set(rules.pawn_moves(s)) == {(2, 4), (1, 3), (1, 5), (0, 3), (0, 5)}


def test_wall_between_the_pawns_means_no_jump(make_state):
    s = make_state(pawns=[(5, 4), (4, 4)], walls=[("H", 4, 4)])
    assert set(rules.pawn_moves(s)) == {(5, 3), (5, 5), (6, 4)}


def test_diagonal_blocked_by_a_wall_beside_the_opponent(make_state):
    # Straight jump blocked by H(3,3); the diagonal to (4,3) is blocked by
    # V(4,3), which also blocks the plain step from (5,4) to (5,3).
    s = make_state(pawns=[(5, 4), (4, 4)], walls=[("H", 3, 3), ("V", 4, 3)])
    assert set(rules.pawn_moves(s)) == {(6, 4), (5, 5), (4, 5)}


# ----- wall legality: geometry --------------------------------------------------

@pytest.mark.parametrize("wall", [
    ("H", 8, 0), ("H", 0, 8), ("V", -1, 0), ("V", 0, -1), ("X", 3, 3)])
def test_walls_outside_the_board_or_with_bad_orientation(make_state, wall):
    assert not rules.is_legal_wall(make_state(), *wall)


def test_wall_anywhere_on_an_empty_board_is_legal(make_state):
    s = make_state()
    assert rules.is_legal_wall(s, "H", 3, 3)
    assert rules.is_legal_wall(s, "V", 0, 0)
    assert rules.is_legal_wall(s, "H", 7, 7)


def test_same_wall_twice_is_illegal(make_state):
    assert not rules.is_legal_wall(make_state(walls=[("H", 3, 3)]), "H", 3, 3)


def test_crossing_walls_are_illegal(make_state):
    s = make_state(walls=[("H", 3, 3)])
    assert not rules.is_legal_wall(s, "V", 3, 3)
    s = make_state(walls=[("V", 3, 3)])
    assert not rules.is_legal_wall(s, "H", 3, 3)


def test_overlapping_horizontal_walls_are_illegal(make_state):
    s = make_state(walls=[("H", 3, 3)])
    assert not rules.is_legal_wall(s, "H", 3, 4)
    assert not rules.is_legal_wall(s, "H", 3, 2)
    assert rules.is_legal_wall(s, "H", 3, 5)    # end to end is fine
    assert rules.is_legal_wall(s, "H", 3, 1)
    assert rules.is_legal_wall(s, "H", 4, 3)    # other row gap


def test_overlapping_vertical_walls_are_illegal(make_state):
    s = make_state(walls=[("V", 3, 3)])
    assert not rules.is_legal_wall(s, "V", 4, 3)
    assert not rules.is_legal_wall(s, "V", 2, 3)
    assert rules.is_legal_wall(s, "V", 5, 3)
    assert rules.is_legal_wall(s, "V", 1, 3)
    assert rules.is_legal_wall(s, "V", 3, 4)    # other column gap


def test_walls_may_touch_without_crossing(make_state):
    s = make_state(walls=[("H", 3, 3)])
    assert rules.is_legal_wall(s, "V", 3, 4)    # meets the wall's end
    assert rules.is_legal_wall(s, "V", 2, 3)    # T-junction on the wall


# ----- wall legality: the path rule ---------------------------------------------

def test_wall_that_traps_player_zero_is_illegal(make_state):
    # Barrier over columns 0..7 plus a vertical wall closes column 8's access.
    barrier = [("H", 7, 0), ("H", 7, 2), ("H", 7, 4), ("H", 7, 6)]
    s = make_state(walls=barrier)
    assert not rules.is_legal_wall(s, "V", 7, 7)
    assert rules.is_legal_wall(s, "V", 0, 0)       # unrelated wall is fine


def test_wall_that_traps_player_one_is_illegal(make_state):
    barrier = [("H", 0, 0), ("H", 0, 2), ("H", 0, 4), ("H", 0, 6)]
    s = make_state(walls=barrier)
    assert not rules.is_legal_wall(s, "V", 0, 7)
    assert rules.is_legal_wall(s, "V", 5, 0)


def test_wall_that_only_lengthens_the_path_is_legal(make_state):
    s = make_state()
    assert rules.is_legal_wall(s, "H", 7, 4)


# ----- legal_walls ---------------------------------------------------------------

def test_legal_walls_on_an_empty_board(make_state):
    assert len(rules.legal_walls(make_state())) == 2 * 8 * 8


def test_legal_walls_excludes_overlaps_and_crossings(make_state):
    walls = rules.legal_walls(make_state(walls=[("H", 3, 3)]))
    assert len(walls) == 128 - 4            # H(3,3), H(3,2), H(3,4), V(3,3)
    for gone in [("H", 3, 3), ("H", 3, 2), ("H", 3, 4), ("V", 3, 3)]:
        assert gone not in walls


def test_touching_filter_keeps_only_walls_on_those_edges(make_state):
    s = make_state()
    path = pathfinding.shortest_path(s, 1)       # straight down column 4
    assert path == [(r, 4) for r in range(9)]
    walls = rules.legal_walls(s, touching=pathfinding.path_edges(path))
    # Only H walls anchored at column 3 or 4 cross column 4: 8 rows x 2.
    assert set(walls) == {("H", r, c) for r in range(8) for c in (3, 4)}


def random_position(seed, plies):
    """Random legal game prefix, using only is_legal_wall for wall legality."""
    rng = random.Random(seed)
    s = GameState.new()
    for _ in range(plies):
        if s.winner() is not None:
            break
        if s.walls_left[s.current] > 0 and rng.random() < 0.5:
            for _ in range(30):
                wall = rng.choice(ALL_ANCHORS)
                if rules.is_legal_wall(s, *wall):
                    s.apply(("wall", *wall))
                    break
            else:
                s.apply(("move", *rng.choice(rules.pawn_moves(s))))
        else:
            s.apply(("move", *rng.choice(rules.pawn_moves(s))))
    return s


@pytest.mark.parametrize("seed", range(8))
def test_legal_walls_matches_brute_force_and_both_paths_exist(seed):
    # The BFS shortcut in legal_walls must give exactly the same answer as
    # checking every anchor one by one with is_legal_wall.
    s = random_position(seed, plies=40)
    brute = {w for w in ALL_ANCHORS if rules.is_legal_wall(s, *w)}
    assert set(rules.legal_walls(s)) == brute
    assert pathfinding.has_path(s, 0) and pathfinding.has_path(s, 1)
