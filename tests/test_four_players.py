"""Tests for the four-player extension of the engine (game/state.py, rules.py)."""
import random

import pytest

from game import rules
from game.moves import is_legal_move, legal_moves
from game.pathfinding import has_path, shortest_distance
from game.state import GameState


@pytest.fixture
def four():
    return GameState.new(9, None, 4)


def test_four_player_setup(four):
    assert four.pawns == [(8, 4), (0, 4), (4, 0), (4, 8)]
    assert four.walls_left == [5, 5, 5, 5] and four.starting_walls == 5
    assert four.current == 0


def test_two_player_defaults_are_unchanged():
    two = GameState.new()
    assert two.walls_left == [10, 10] and len(two.pawns) == 2


@pytest.mark.parametrize("size, walls, players",
                         [(9, None, 3), (9, None, 1), (2, None, 2), (9, -1, 2)])
def test_invalid_settings_are_rejected(size, walls, players):
    with pytest.raises(ValueError):
        GameState.new(size, walls, players)


@pytest.mark.parametrize("player, square", [(0, (0, 3)), (1, (8, 0)), (2, (2, 8)), (3, (6, 0))])
def test_each_player_wins_on_their_own_edge(four, player, square):
    four.pawns[player] = square
    assert four.winner() == player


@pytest.mark.parametrize("player, wrong_square",
                         [(0, (8, 3)), (1, (0, 3)), (2, (4, 0)), (3, (4, 8))])
def test_starting_squares_are_not_goals(four, player, wrong_square):
    assert not four.goal_reached(player, wrong_square)


def test_turns_cycle_through_all_four_players(four):
    order = []
    for _ in range(8):
        order.append(four.current)
        four.apply(legal_moves(four)[0])
    assert order == [0, 1, 2, 3, 0, 1, 2, 3]


def test_undo_works_across_the_wrap_around(four):
    start = four.key()
    played = []
    for _ in range(6):
        move = legal_moves(four)[0]
        four.apply(move)
        played.append(move)
    for move in reversed(played):
        four.undo(move)
    assert four.key() == start and four.current == 0


def test_jump_over_a_neighbouring_pawn(four):
    four.pawns = [(5, 4), (4, 4), (0, 0), (8, 8)]
    assert (3, 4) in rules.pawn_moves(four)


def test_diagonal_moves_when_the_landing_square_is_taken(four):
    four.pawns = [(5, 4), (4, 4), (3, 4), (8, 8)]
    moves = set(rules.pawn_moves(four))
    assert (3, 4) not in moves and {(4, 3), (4, 5)} <= moves


def test_a_pawn_never_moves_onto_any_other_pawn(four):
    rng = random.Random(5)
    for _ in range(40):
        if four.winner() is not None:
            break
        four.apply(rng.choice(legal_moves(four)))
        for player in range(4):
            assert (four.pawns[player] not in
                    [p for i, p in enumerate(four.pawns) if i != player])


def test_goal_row_is_only_defined_for_the_row_players(four):
    assert four.goal_row(0) == 0 and four.goal_row(1) == 8
    with pytest.raises(ValueError):
        four.goal_row(2)


def test_path_rule_protects_the_column_goal_players(four):
    # A wall column right next to player 2's goal edge must not close it off completely.
    walls = [("V", 0, 7), ("V", 2, 7), ("V", 4, 7), ("V", 6, 7)]
    for wall in walls:
        assert four.is_legal_wall(*wall)
        four.walls.add(wall)
        four.blocked |= rules.wall_edges(*wall)
    assert has_path(four, 2)
    assert not four.is_legal_wall("V", 7, 7) or has_path(four, 2)


@pytest.mark.parametrize("seed", range(4))
def test_random_four_player_games_keep_every_invariant(seed):
    rng = random.Random(seed)
    state = GameState.new(9, None, 4)
    start, played = state.key(), []
    for _ in range(60):
        if state.winner() is not None:
            break
        move = rng.choice(legal_moves(state))
        assert is_legal_move(state, move)
        state.apply(move)
        played.append(move)
        assert all(has_path(state, p) for p in range(4))
        assert all(shortest_distance(state, p) is not None for p in range(4))
        assert min(state.walls_left) >= 0
    for move in reversed(played):
        state.undo(move)
    assert state.key() == start
