"""Tests for game/moves.py: move tuples, generation, validation, playouts."""
import random

import pytest

from game import moves, pathfinding, rules
from game.state import GameState


def wall_edge_union(state):
    edges = set()
    for wall in state.walls:
        edges |= rules.wall_edges(*wall)
    return edges


def test_constructors_and_predicates():
    assert moves.pawn_move(3, 4) == ("move", 3, 4)
    assert moves.wall_move("H", 1, 2) == ("wall", "H", 1, 2)
    assert moves.is_pawn_move(("move", 1, 1))
    assert not moves.is_wall_move(("move", 1, 1))
    assert moves.is_wall_move(("wall", "V", 0, 0))
    assert not moves.is_pawn_move(("wall", "V", 0, 0))


def test_legal_moves_at_the_start(make_state):
    legal = moves.legal_moves(make_state())
    pawn = [m for m in legal if moves.is_pawn_move(m)]
    walls = [m for m in legal if moves.is_wall_move(m)]
    assert set(pawn) == {("move", 7, 4), ("move", 8, 3), ("move", 8, 5)}
    assert len(walls) == 128
    assert len(legal) == len(set(legal))            # no duplicates


def test_no_wall_moves_when_none_left(make_state):
    s = make_state()
    s.walls_left = [0, 10]
    legal = moves.legal_moves(s)
    assert len(legal) == 3 and all(moves.is_pawn_move(m) for m in legal)


def test_candidate_moves_at_the_start(make_state):
    s = make_state()
    candidates = moves.candidate_moves(s)
    # 3 pawn moves + the 16 H walls that cross column 4 (player 1's path).
    assert len(candidates) == 3 + 16
    assert set(candidates) <= set(moves.legal_moves(s))


def test_candidate_walls_all_touch_the_opponent_path(make_state):
    s = make_state(walls=[("H", 3, 3), ("V", 5, 5)], pawns=[(6, 2), (2, 6)])
    path = pathfinding.shortest_path(s, 1)
    on_path = pathfinding.path_edges(path)
    walls = moves.candidate_walls(s)
    assert walls
    for wall in walls:
        assert not rules.wall_edges(*wall[1:]).isdisjoint(on_path)
    assert set(walls) <= set(moves.legal_moves(s))


def test_candidate_walls_empty_without_walls_left(make_state):
    s = make_state()
    s.walls_left = [0, 10]
    assert moves.candidate_walls(s) == []
    assert all(moves.is_pawn_move(m) for m in moves.candidate_moves(s))


def test_is_legal_move_accepts_legal_moves(make_state):
    s = make_state()
    assert moves.is_legal_move(s, ("move", 7, 4))
    assert moves.is_legal_move(s, ("wall", "H", 3, 3))
    assert moves.is_legal_move(s, ["move", 7, 4])           # list form


@pytest.mark.parametrize("bad", [
    None, (), "move", ("move", 1), ("move", 6, 4), ("move", 7, 4, 1),
    ("jump", 7, 4), ("wall", "H", 9, 9), ("wall", "H", 3), ("wall", "Q", 1, 1),
])
def test_is_legal_move_rejects_illegal_or_malformed(make_state, bad):
    assert not moves.is_legal_move(make_state(), bad)


def test_is_legal_move_checks_walls_left(make_state):
    s = make_state()
    s.walls_left = [0, 10]
    assert not moves.is_legal_move(s, ("wall", "H", 3, 3))


def test_is_legal_move_rejects_wall_that_traps_a_player(make_state):
    barrier = [("H", 7, 0), ("H", 7, 2), ("H", 7, 4), ("H", 7, 6)]
    assert not moves.is_legal_move(make_state(walls=barrier),
                                   ("wall", "V", 7, 7))


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_random_playout_keeps_every_invariant(seed):
    rng = random.Random(seed)
    s = GameState.new()
    start = s.key()
    played = []
    for _ in range(40):
        if s.winner() is not None:
            break
        move = rng.choice(moves.legal_moves(s))
        assert moves.is_legal_move(s, move)
        s.apply(move)
        played.append(move)
        assert s.blocked == wall_edge_union(s)
        assert pathfinding.has_path(s, 0) and pathfinding.has_path(s, 1)
        assert min(s.walls_left) >= 0
    assert played
    for move in reversed(played):          # search relies on exact undo
        s.undo(move)
    assert s.key() == start and s.blocked == set()
