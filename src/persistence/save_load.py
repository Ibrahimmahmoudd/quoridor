"""Human-readable, validated JSON save files."""

import json

from game import rules
from game.pathfinding import has_path
from game.state import GameState


def save_game(state, path):
    """Save the current position; move history is not part of a save."""
    data = {
        "version": 1,
        "size": state.size,
        "players": len(state.pawns),
        "starting_walls": state.starting_walls,
        "pawns": state.pawns,
        "walls": sorted(state.walls),
        "walls_left": state.walls_left,
        "current": state.current,
    }
    with open(path, "w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)


def load_game(path):
    """Load a position and reject malformed or impossible saved layouts.

    Raises OSError if the file cannot be read and ValueError for everything
    else that is wrong with it (not JSON, wrong shape, missing fields,
    impossible layout), so callers need only these two cases.
    """
    with open(path, encoding="utf-8") as stream:
        data = json.load(stream)        # invalid JSON raises JSONDecodeError (a ValueError)
    if not isinstance(data, dict):
        raise ValueError("save file must contain a JSON object")
    try:
        return _state_from_data(data)
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"malformed save file: {error!r}") from error


def _state_from_data(data):
    """Build and validate a GameState from the decoded JSON object."""
    if data.get("version") != 1:
        raise ValueError("unsupported save version")
    size = data["size"]
    players = data["players"]
    stock = data["starting_walls"]
    if any(type(value) is not int for value in (size, players, stock)):
        raise ValueError("invalid game settings")
    state = GameState.new(size=size, walls=stock, players=players)
    pawns = data["pawns"]
    if (len(pawns) != players or any(
            not isinstance(pawn, list) or len(pawn) != 2
            or any(type(part) is not int or not 0 <= part < size for part in pawn)
            for pawn in pawns)
            or len({tuple(pawn) for pawn in pawns}) != players):
        raise ValueError("invalid pawn positions")
    state.pawns = [tuple(pawn) for pawn in pawns]
    walls = data["walls"]
    if not isinstance(walls, list):
        raise ValueError("invalid walls")
    for wall in walls:
        if (not isinstance(wall, list) or len(wall) != 3
                or not isinstance(wall[0], str)
                or any(type(part) is not int for part in wall[1:])
                or not rules._wall_fits(state, *wall)):
            raise ValueError("invalid wall layout")
        item = tuple(wall)
        state.walls.add(item)
        state.blocked.update(rules.wall_edges(*item))
    counts = data["walls_left"]
    if (not isinstance(counts, list) or len(counts) != players
            or any(type(count) is not int or not 0 <= count <= stock
                   for count in counts)
            or sum(stock - count for count in counts) != len(walls)):
        raise ValueError("invalid wall counts")
    state.walls_left = counts
    current = data["current"]
    if type(current) is not int or not 0 <= current < players:
        raise ValueError("invalid current player")
    state.current = current
    if not all(has_path(state, player) for player in range(players)):
        raise ValueError("wall layout blocks a player")
    return state
