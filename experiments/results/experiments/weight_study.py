"""Find and record a position where an evaluation weight changes a move."""

import argparse
import json
from pathlib import Path

from ai.alphabeta import search
from ai.evaluation import DEFAULT_WEIGHTS, EvaluationWeights
from .pruning_bench import sample_positions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--positions", type=int, default=100)
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--seed", type=int, default=472)
    parser.add_argument("--output", default="experiments/results/weight_example.json")
    args = parser.parse_args()
    changed = EvaluationWeights(path=20, walls=50, mobility=1)
    example = None
    for index, state in enumerate(sample_positions(args.positions, args.seed)):
        first = search(state, args.depth, weights=DEFAULT_WEIGHTS)
        second = search(state, args.depth, weights=changed)
        if first.move != second.move:
            example = {"position_index": index, "size": state.size,
                       "pawns": state.pawns, "walls": sorted(state.walls),
                       "walls_left": state.walls_left, "current": state.current,
                       "depth": args.depth,
                       "default_weights": vars(DEFAULT_WEIGHTS),
                       "changed_weights": vars(changed),
                       "default_move": first.move, "changed_move": second.move}
            break
    if example is None:
        raise RuntimeError("no decision change found; try more positions")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(example, indent=2), encoding="utf-8")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
