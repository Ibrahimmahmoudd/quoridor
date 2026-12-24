# Quoridor with Classical AI

A Python and Pygame implementation of the board game **Quoridor**, with a computer opponent built on classical search: minimax, alpha-beta pruning and iterative deepening.

## Demo video

**Watch the demo:** https://drive.google.com/file/d/1oUuIK81_vFju_0u7I4q6VdKdPyTll707/view?usp=drivesdk

## GUI screenshots

Add screenshots to the `screenshots/` folder using these filenames; the image links below are placeholders until the captures are added.

### Main menu

![Main menu screenshot](screenshots/main-menu.png)

### Gameplay

![Gameplay screenshot](screenshots/gameplay.png)

### Wall placement

![Wall placement screenshot](screenshots/wall-placement.png)

## 4-player mode
![Wall placement screenshot](screenshots/four-players-mode.png)

## The game

Each player moves a pawn across a 9×9 board and tries to be the first to reach the opposite side. On each turn you either **move your pawn** or **place a wall**.

- A pawn moves one square up, down, left or right, and cannot pass through walls.
- If the pawns are adjacent, you may jump over your opponent. If a wall or the board edge blocks the straight jump, you may move diagonally around them.
- Each player has 10 walls. A wall is two squares long and cannot overlap or cross another wall.
- A wall may never cut off a player’s last path to the goal. This is checked with breadth-first search (BFS).

## Features

- Human vs Human and Human vs Computer modes
- Three computer levels: Easy, Medium and Hard
- Choice of playing first or second against the computer
- Highlighted pawn moves and a wall preview showing whether the placement is legal
- Turn indicator, walls left, game messages and winner announcement
- Undo, redo, reset, save and load
- Board sizes 5×5, 7×7, 9×9 and 11×11, with selectable wall counts
- Local four-player mode (human players only, 5 walls each by default)

## Installation

You need **Python 3.10 or newer**.

```bash
git clone https://github.com/Ibrahimmahmoudd/quoridor.git
cd quoridor
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install the dependencies and start the game:

```bash
python -m pip install -r requirements.txt
python main.py
```

## Controls

| Action | Control |
|---|---|
| Move your pawn | Left-click a highlighted square |
| Place a wall | Left-click a groove between squares |
| Switch wall direction at a corner | Space or right-click |
| Undo / Redo | Z / Y |
| Reset the game | N |
| Save / Load | S / L |
| Return to the menu (quit from the menu) | Esc |

Undo, redo, reset, save, load and menu also have buttons in the side panel.

A saved game is written to `quoridor_save.json` in the folder you run the game from. It stores the position, not the move history.

## Computer levels

| Level | How it chooses a move |
|---|---|
| Easy | Greedy: moves along the shortest path to the goal and never places walls |
| Medium | Minimax to depth 3, without pruning |
| Hard | Alpha-beta with iterative deepening, move ordering and a transposition table, within 2 seconds per move |

To keep the search fast, Medium and Hard consider all legal pawn moves but only the walls that block the opponent’s current shortest path. Human players can place any legal wall.

### Evaluation function

Positions are scored from the computer’s point of view:

| Feature | Weight |
|---|---|
| Difference in shortest path length (opponent minus own) | 20 |
| Difference in walls left (own minus opponent) | 3 |
| Difference in available pawn moves (own minus opponent) | 1 |

A win or loss scores ±100,000, far beyond any other position.

## Project structure

```text
quoridor/
├── main.py            # Entry point
├── src/
│   ├── game/          # Rules, state, move generation, pathfinding, history
│   ├── ai/            # Evaluation, move ordering and search
│   ├── ui/            # Pygame board, menus and input handling
│   └── persistence/   # Save and load
├── screenshots/       # GUI screenshots referenced in this README
├── experiments/       # Matches and benchmarks
└── tests/             # Automated tests
```

## Running the tests

```bash
python -m pytest
```

## Running the experiments

First set the Python path:

```bash
# Windows (PowerShell)
$env:PYTHONPATH = "src"

# macOS / Linux
export PYTHONPATH=src
```

Then run any of these:

```bash
python -m experiments.tournament --games 50         # matches between players
python -m experiments.chart                         # win-rate table and chart
python -m experiments.pruning_bench --positions 20  # minimax vs alpha-beta nodes
python -m experiments.depth_stats --positions 20    # iterative deepening depth
python -m experiments.table_bench --positions 20    # transposition table effect
python -m experiments.weight_study --positions 100  # effect of changing a weight
```

Results are saved in `experiments/results/`. A full tournament can take a long time.

