"""AI and bonus feature checks that also run without pytest."""

import io
import json
import random
import time
import unittest
from unittest.mock import mock_open, patch

from ai import easy_move, hard_move, medium_move
from ai import alphabeta, minimax
from game.history import GameHistory
from game.moves import is_legal_move, legal_moves
from game import rules
from game.pathfinding import has_path, shortest_distance
from game.state import GameState
from persistence import load_game, save_game


class AIAndBonusTests(unittest.TestCase):
    def test_all_ai_levels_return_legal_move_without_mutation(self):
        state = GameState.new()
        before = state.key()
        for chooser in (easy_move, medium_move, hard_move):
            move = chooser(state)
            self.assertTrue(is_legal_move(state, move))
            self.assertEqual(state.key(), before)

    def test_alphabeta_matches_minimax_at_fixed_depth(self):
        state = GameState.new(size=5, walls=2)
        plain = minimax.search(state, depth=3)
        pruned = alphabeta.search(state, depth=3)
        self.assertEqual(plain.score, pruned.score)
        self.assertLessEqual(pruned.nodes, plain.nodes)

    def test_hard_respects_time_limit(self):
        state = GameState.new()
        started = time.monotonic()
        move = hard_move(state, time_limit=0.25)
        self.assertTrue(is_legal_move(state, move))
        self.assertLess(time.monotonic() - started, 0.40)

    def test_four_player_paths_and_turn_cycle(self):
        state = GameState.new(players=4)
        self.assertEqual(state.walls_left, [5, 5, 5, 5])
        self.assertTrue(all(has_path(state, player) for player in range(4)))
        self.assertEqual(shortest_distance(state, 2), 8)
        played = []
        for expected in (1, 2, 3, 0):
            move = legal_moves(state)[0]
            state.apply(move)
            played.append(move)
            self.assertEqual(state.current, expected)
        for move in reversed(played):
            state.undo(move)
        self.assertEqual(state.current, 0)

    def test_four_player_pawn_jumps_and_goal_edges(self):
        state = GameState.new(players=4)
        state.pawns = [(5, 4), (4, 4), (2, 0), (2, 8)]
        self.assertIn((3, 4), rules.pawn_moves(state, 0))
        self.assertNotIn((4, 4), rules.pawn_moves(state, 0))
        state.pawns[2] = (2, 8)
        state.pawns[3] = (3, 7)
        self.assertEqual(state.winner(), 2)

    def test_random_two_player_playout_and_exact_undo(self):
        rng = random.Random(472)
        state = GameState.new()
        start = state.key()
        played = []
        for _ in range(40):
            if state.winner() is not None:
                break
            move = rng.choice(legal_moves(state))
            self.assertTrue(is_legal_move(state, move))
            state.apply(move)
            played.append(move)
            self.assertTrue(all(has_path(state, player) for player in range(2)))
        for move in reversed(played):
            state.undo(move)
        self.assertEqual(state.key(), start)

    def test_history_and_save_load(self):
        state = GameState.new(size=5, walls=3)
        history = GameHistory(state)
        move = ("wall", "H", 1, 1)
        history.play(move)
        snapshot = state.key()
        history.undo()
        history.redo()
        self.assertEqual(state.key(), snapshot)
        writer = mock_open()
        with patch("builtins.open", writer):
            save_game(state, "save.json")
        saved = "".join(call.args[0] for call in writer().write.call_args_list)
        self.assertEqual(json.loads(saved)["size"], 5)
        with patch("builtins.open", return_value=io.StringIO(saved)):
            loaded = load_game("save.json")
        self.assertEqual(loaded.key(), snapshot)


if __name__ == "__main__":
    unittest.main()
