"""Create a simple SVG win-rate chart from tournament results."""

import argparse
import json
from pathlib import Path
from statistics import mean


def make_chart(data):
    matches = data["matches"]
    width, left, top, row_height = 850, 260, 70, 75
    height = top + row_height * len(matches) + 50
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="30" y="38" font-family="Arial" font-size="24">AI match win rates</text>']
    for index, match in enumerate(matches):
        a, b = match["pair"]
        games = match["games"]
        a_wins = match["wins"].get(a, 0)
        b_wins = match["wins"].get(b, 0)
        draws = games - a_wins - b_wins
        y = top + index * row_height
        scale = 500 / games
        parts += [f'<text x="30" y="{y + 21}" font-family="Arial" font-size="16">{a} vs {b}</text>',
                  f'<rect x="{left}" y="{y}" width="{a_wins * scale:.1f}" height="30" fill="#2878b5"/>',
                  f'<rect x="{left + a_wins * scale:.1f}" y="{y}" width="{b_wins * scale:.1f}" height="30" fill="#e88930"/>',
                  f'<rect x="{left + (a_wins + b_wins) * scale:.1f}" y="{y}" width="{draws * scale:.1f}" height="30" fill="#aaa"/>',
                  f'<text x="{left}" y="{y + 52}" font-family="Arial" font-size="13">{a}: {a_wins}  |  {b}: {b_wins}  |  draws: {draws}  ({games} games)</text>']
    parts.append('</svg>')
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="experiments/results/tournament.json")
    parser.add_argument("--output", default="experiments/results/win_rates.svg")
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(make_chart(data), encoding="utf-8")
    print(f"Wrote {output}")
    report = [
        "# Tournament results", "",
        f"Each pairing played {data['matches'][0]['games']} games with alternating sides. "
        f"Hard had {data['hard_seconds']} seconds per move. Base seed: {data['seed']}. "
        "Games still in progress after 200 moves counted as draws.", "",
        "| First agent (A) | Other agent (B) | Games | A wins | B wins | Draws | A win rate | B win rate | Mean moves |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for match in data["matches"]:
        a, b = match["pair"]
        records = match["records"]
        n = len(records)
        aw = sum(row["winner"] == a for row in records)
        bw = sum(row["winner"] == b for row in records)
        report.append(f"| {a} | {b} | {n} | {aw} | {bw} | {n-aw-bw} | "
                      f"{aw/n:.0%} | {bw/n:.0%} | {mean(r['plies'] for r in records):.1f} |")
    report += ["", "Easy uses the greedy shortest-path policy. The assignment targets "
               "are 70% for Hard against Easy and 90% for Hard against Random. "
               "Win rates include draws in the denominator. Each game uses the standard "
               "opening. Deterministic agents can repeat identical games when sides repeat."]
    output.with_suffix(".md").write_text("\n".join(report) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
