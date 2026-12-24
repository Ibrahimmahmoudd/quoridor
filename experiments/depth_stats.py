"""Measure completed iterative-deepening depth on sampled game positions."""

import argparse
import csv
from pathlib import Path

from ai.iterative import search
from .pruning_bench import sample_positions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--positions", type=int, default=20)
    parser.add_argument("--seed", type=int, default=472)
    parser.add_argument("--seconds", type=float, default=2.0)
    parser.add_argument("--output", default="experiments/results/depth.csv")
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["position", "depth", "nodes", "elapsed"])
        writer.writeheader()
        for index, state in enumerate(sample_positions(args.positions, args.seed)):
            result = search(state, args.seconds)
            writer.writerow({"position": index, "depth": result.depth,
                             "nodes": result.nodes, "elapsed": result.elapsed})
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
