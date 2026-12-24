"""Run side-alternating AI matches and write machine-readable results.

Examples:
    python -m experiments.tournament --games 50 --output results.json
"""

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from ai import easy_move, hard_move, medium_move
from game.moves import is_legal_move, legal_moves
from game.state import GameState


def random_move(state, rng):
    return rng.choice(legal_moves(state))


def play_game(first, second, rng, max_plies=200, hard_seconds=2.0, medium_cache=None):
    state = GameState.new()
    agents = (first, second)
    plies = 0
    for _ in range(max_plies):
        if state.winner() is not None:
            break
        name = agents[state.current]
        if name == "Medium" and medium_cache is not None:
            key = state.key()
            if key not in medium_cache:
                medium_cache[key] = medium_move(state)
            move = medium_cache[key]
        else:
            move = (random_move(state, rng) if name == "Random" else
                hard_move(state, hard_seconds) if name == "Hard" else
                medium_move(state) if name == "Medium" else easy_move(state))
        if not is_legal_move(state, move):
            raise RuntimeError(f"{name} returned an illegal move: {move}")
        state.apply(move)
        plies += 1
    winner = state.winner()
    return {"first": first, "second": second,
            "winner": agents[winner] if winner is not None else None,
            "plies": plies}


def run_pair(a, b, games, seed=0, hard_seconds=2.0):
    rng = random.Random(seed)
    records = [play_game(a, b, rng, hard_seconds=hard_seconds)
               if index % 2 == 0 else
               play_game(b, a, rng, hard_seconds=hard_seconds)
               for index in range(games)]
    wins = Counter(record["winner"] for record in records)
    return {"pair": [a, b], "games": games, "wins": dict(wins),
            "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=50)
    parser.add_argument("--seed", type=int, default=472)
    parser.add_argument("--hard-seconds", type=float, default=2.0)
    parser.add_argument("--output", default="experiments/results/tournament.json")
    args = parser.parse_args()
    if args.games < 1:
        parser.error("--games must be positive")
    pairs = [("Easy", "Medium"), ("Easy", "Hard"),
             ("Medium", "Hard"), ("Random", "Hard")]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = output.with_suffix(".progress.json")
    settings = {"seed": args.seed, "hard_seconds": args.hard_seconds,
                "games_per_pair": args.games}
    result = {"settings": settings, **settings, "matches": [
        {"pair": pair, "records": []} for pair in pairs]}
    if checkpoint.exists():
        result = json.loads(checkpoint.read_text(encoding="utf-8"))
        if result["settings"] != settings:
            parser.error("checkpoint settings differ; choose another --output")
    medium_cache = {}
    for index, match in enumerate(result["matches"]):
        a, b = match["pair"]
        records = match["records"]
        for game in range(len(records), args.games):
            rng = random.Random(args.seed + index * args.games + game)
            sides = (a, b) if game % 2 == 0 else (b, a)
            records.append(play_game(*sides, rng, hard_seconds=args.hard_seconds,
                                     medium_cache=medium_cache))
            temporary = checkpoint.with_suffix(".tmp")
            temporary.write_text(json.dumps(result), encoding="utf-8")
            temporary.replace(checkpoint)
        match["games"] = len(records)
        match["wins"] = dict(Counter(r["winner"] for r in records))
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
