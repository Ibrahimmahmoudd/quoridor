"""Compare depth-3 minimax and alpha-beta node counts on sampled positions."""

import argparse
import csv
import random
from pathlib import Path

from ai import alphabeta, minimax
from game.moves import legal_moves
from game.state import GameState


def sample_positions(count, seed):
    rng = random.Random(seed)
    for _ in range(count):
        state = GameState.new()
        for _ in range(rng.randint(3, 12)):
            if state.winner() is not None:
                break
            state.apply(rng.choice(legal_moves(state)))
        if state.winner() is None:
            yield state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--positions", type=int, default=20)
    parser.add_argument("--depth", type=int, default=3)
    parser.add_argument("--seed", type=int, default=472)
    parser.add_argument("--output", default="experiments/results/pruning.csv")
    args = parser.parse_args()
    if args.positions < 1 or args.depth < 3:
        parser.error("positions must be positive and depth at least 3")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["position", "depth",
                                                   "minimax_nodes", "alphabeta_nodes"])
        writer.writeheader()
        for index, state in enumerate(sample_positions(args.positions, args.seed)):
            before = state.key()
            plain = minimax.search(state, args.depth)
            pruned = alphabeta.search(state, args.depth, use_table=False)
            assert state.key() == before
            assert plain.score == pruned.score
            writer.writerow({"position": index, "depth": args.depth,
                             "minimax_nodes": plain.nodes,
                             "alphabeta_nodes": pruned.nodes})
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
