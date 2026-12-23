"""Shared test setup: headless pygame and a state builder."""
import os

import pytest

# Run pygame without a window or a sound card. Must be set before pygame loads.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game import rules  # noqa: E402
from game.state import GameState  # noqa: E402


@pytest.fixture
def make_state():
    """Build a position directly, without playing the moves that lead to it.

    walls   -- iterable of (orient, row, col) to place
    pawns   -- optional [(row, col) of player 0, (row, col) of player 1]
    current -- player to move
    """
    def build(walls=(), pawns=None, current=0, size=9):
        state = GameState.new(size)
        for wall in walls:
            state.walls.add(wall)
            state.blocked |= rules.wall_edges(*wall)
        if pawns is not None:
            state.pawns = list(pawns)
        state.current = current
        return state
    return build


@pytest.fixture(scope="session")
def pygame_session():
    """pygame initialised once for the whole run (headless, see above)."""
    pygame = pytest.importorskip("pygame")
    pygame.init()
    yield pygame
    pygame.quit()
