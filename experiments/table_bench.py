"""Compare alpha-beta with and without the transposition-table bonus."""

import argparse
import csv
from pathlib import Path

from ai import alphabeta
from .pruning_bench import sample_positions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--positions", type=int, default=20)
    parser.add_argument("--depth", type=int, default=4)
    parser.add_argument("--seed", type=int, default=472)
    parser.add_argument("--output", default="experiments/results/table.csv")
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["position", "depth",
                                                   "plain_nodes", "table_nodes"])
        writer.writeheader()
        for index, state in enumerate(sample_positions(args.positions, args.seed)):
            plain = alphabeta.search(state, args.depth, use_table=False)
            table = alphabeta.search(state, args.depth, use_table=True)
            assert plain.score == table.score
            writer.writerow({"position": index, "depth": args.depth,
                             "plain_nodes": plain.nodes,
                             "table_nodes": table.nodes})
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
