"""Tests for game/state.py: setup, apply/undo, winner, copying."""
import copy

import pytest

from game import rules
from game.state import GameState


def wall_edge_union(state):
    edges = set()
    for wall in state.walls:
        edges |= rules.wall_edges(*wall)
    return edges


def test_new_state_defaults():
    s = GameState.new()
    assert s.size == 9
    assert s.pawns == [(8, 4), (0, 4)]
    assert s.walls == set() and s.blocked == set()
    assert s.walls_left == [10, 10]
    assert s.current == 0
    assert s.winner() is None


def test_custom_size_and_wall_count():
    s = GameState.new(5, 3)
    assert s.pawns == [(4, 2), (0, 2)]
    assert s.walls_left == [3, 3]


@pytest.mark.parametrize("size,walls", [(2, 10), (9, -1)])
def test_invalid_arguments_are_rejected(size, walls):
    with pytest.raises(ValueError):
        GameState.new(size, walls)


def test_goal_rows():
    s = GameState.new()
    assert s.goal_row(0) == 0
    assert s.goal_row(1) == 8


def test_apply_pawn_move():
    s = GameState.new()
    s.apply(("move", 7, 4))
    assert s.pawns == [(7, 4), (0, 4)]
    assert s.current == 1
    assert s.walls_left == [10, 10]


def test_apply_wall_updates_everything():
    s = GameState.new()
    s.apply(("wall", "H", 3, 3))
    assert ("H", 3, 3) in s.walls
    assert s.walls_left == [9, 10]
    assert s.current == 1
    assert len(s.blocked) == 4
    # H wall at (3, 3) blocks the vertical steps in columns 3 and 4, both ways
    for edge in [(3, 3, 4, 3), (4, 3, 3, 3), (3, 4, 4, 4), (4, 4, 3, 4)]:
        assert edge in s.blocked


def test_undo_pawn_move_restores_position():
    s = GameState.new()
    start = s.key()
    s.apply(("move", 7, 4))
    s.undo(("move", 7, 4))
    assert s.key() == start


def test_undo_wall_restores_position():
    s = GameState.new()
    start = s.key()
    s.apply(("wall", "V", 2, 5))
    s.undo(("wall", "V", 2, 5))
    assert s.key() == start
    assert s.blocked == set()


def test_undo_accepts_list_form_of_a_move():
    s = GameState.new()
    s.apply(("move", 7, 4))
    s.undo(["move", 7, 4])          # e.g. a move loaded from JSON
    assert s.pawns[0] == (8, 4)


def test_undo_must_match_latest_move_and_leaves_state_alone():
    s = GameState.new()
    s.apply(("move", 7, 4))
    before = s.key()
    with pytest.raises(ValueError):
        s.undo(("move", 8, 3))
    assert s.key() == before
    s.undo(("move", 7, 4))           # the real latest move still works
    assert s.pawns[0] == (8, 4)


def test_undo_with_empty_history_raises():
    with pytest.raises(ValueError):
        GameState.new().undo(("move", 7, 4))


def test_blocked_stays_in_sync_with_walls():
    s = GameState.new()
    played = [("wall", "H", 3, 3), ("wall", "V", 3, 5), ("move", 7, 4),
              ("wall", "H", 5, 0)]
    for move in played:
        s.apply(move)
        assert s.blocked == wall_edge_union(s)
    for move in reversed(played):
        s.undo(move)
        assert s.blocked == wall_edge_union(s)
    assert s.blocked == set()


def test_winner_for_each_player():
    s = GameState.new()
    s.pawns[0] = (0, 4)
    assert s.winner() == 0
    s = GameState.new()
    s.pawns[1] = (8, 0)
    assert s.winner() == 1


def test_key_is_hashable_and_tells_positions_apart():
    a, b = GameState.new(), GameState.new()
    assert a.key() == b.key()
    assert {a.key(): 1}[b.key()] == 1
    b.apply(("move", 7, 4))
    assert a.key() != b.key()


def test_deepcopy_is_independent():
    # The UI hands the AI thread a deepcopy, so the copy's undo stack and
    # sets must not be shared with the original.
    a = GameState.new()
    a.apply(("wall", "H", 3, 3))
    b = copy.deepcopy(a)
    assert b.key() == a.key()
    b.apply(("move", 0, 3))
    b.undo(("move", 0, 3))
    b.undo(("wall", "H", 3, 3))
    assert ("H", 3, 3) in a.walls
    assert len(a.blocked) == 4 and a.current == 1 and a.walls_left == [9, 10]


def test_delegating_methods_use_the_rules(make_state):
    s = make_state(walls=[("H", 7, 4)])
    assert set(s.legal_pawn_moves()) == {(8, 3), (8, 5)}
    assert s.is_legal_wall("H", 3, 3)
    assert not s.is_legal_wall("H", 7, 4)      # already there
