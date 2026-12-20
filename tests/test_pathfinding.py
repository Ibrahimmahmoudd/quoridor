"""Tests for game/pathfinding.py: BFS distances, paths and extra walls."""
from game import pathfinding, rules

# A near-complete barrier below row 7: walls cover columns 0..7, column 8 open.
BARRIER = [("H", 7, 0), ("H", 7, 2), ("H", 7, 4), ("H", 7, 6)]


def test_start_position_distances(make_state):
    s = make_state()
    assert pathfinding.shortest_distance(s, 0) == 8
    assert pathfinding.shortest_distance(s, 1) == 8


def test_path_is_contiguous_and_reaches_goal(make_state):
    s = make_state(walls=[("H", 7, 3), ("H", 7, 5)])
    path = pathfinding.shortest_path(s, 0)
    assert path[0] == s.pawns[0]
    assert path[-1][0] == s.goal_row(0)
    for (r1, c1), (r2, c2) in zip(path, path[1:]):
        assert abs(r1 - r2) + abs(c1 - c2) == 1
        assert (r1, c1, r2, c2) not in s.blocked
    assert len(path) - 1 == pathfinding.shortest_distance(s, 0)


def test_wall_in_front_forces_a_one_step_detour(make_state):
    # H(7,3) covers columns 3 and 4; stepping right to column 5 is enough.
    s = make_state(walls=[("H", 7, 3)])
    assert pathfinding.shortest_distance(s, 0) == 9


def test_longer_detour_picks_the_nearer_opening(make_state):
    # Columns 3..6 closed: column 2 is 2 steps away, column 7 is 3 steps away.
    s = make_state(walls=[("H", 7, 3), ("H", 7, 5)])
    assert pathfinding.shortest_distance(s, 0) == 10


def test_distance_from_another_start_square(make_state):
    s = make_state()
    assert pathfinding.shortest_distance(s, 0, start=(3, 3)) == 3
    assert pathfinding.shortest_distance(s, 1, start=(3, 3)) == 5


def test_already_on_goal_row(make_state):
    s = make_state()
    assert pathfinding.shortest_distance(s, 0, start=(0, 5)) == 0
    assert pathfinding.shortest_path(s, 0, start=(0, 5)) == [(0, 5)]


def test_pawns_do_not_block_paths(make_state):
    s = make_state(pawns=[(8, 4), (7, 4)])
    assert pathfinding.shortest_distance(s, 0) == 8


def test_barrier_leaves_one_long_way_round(make_state):
    s = make_state(walls=BARRIER)
    assert pathfinding.shortest_distance(s, 0) == 12     # 4 right, 8 up


def test_extra_blocked_closes_the_last_gap_without_placing_a_wall(make_state):
    s = make_state(walls=BARRIER)
    closing = rules.wall_edges("H", 7, 7)       # covers columns 7 and 8
    assert pathfinding.has_path(s, 0)
    assert not pathfinding.has_path(s, 0, extra_blocked=closing)
    assert pathfinding.shortest_path(s, 0, extra_blocked=closing) is None
    assert pathfinding.shortest_distance(s, 0, extra_blocked=closing) is None
    assert ("H", 7, 7) not in s.walls and s.blocked == \
        set().union(*(rules.wall_edges(*w) for w in BARRIER))


def test_player_one_paths_are_symmetric(make_state):
    # Mirror image of the barrier test, for the player heading down.
    mirror = [("H", 0, 0), ("H", 0, 2), ("H", 0, 4), ("H", 0, 6)]
    s = make_state(walls=mirror)
    assert pathfinding.shortest_distance(s, 1) == 12


def test_path_edges_are_directed_both_ways():
    path = [(0, 0), (1, 0), (1, 1)]
    assert pathfinding.path_edges(path) == {
        (0, 0, 1, 0), (1, 0, 0, 0), (1, 0, 1, 1), (1, 1, 1, 0)}
    assert pathfinding.path_edges([(2, 2)]) == set()
