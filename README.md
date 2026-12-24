# Quoridor with Classical AI

Python implementation of Quoridor's rules and three computer opponents. The
game engine supports two players and an optional four-player human game.

## Current status

The game engine, AI, save/load, undo/redo controller, and experiment scripts are
implemented. The graphical UI and `main.py` entry point are being developed on
the separate `feat/ui` branch. Screenshots, video, and final report results will
be added after integration and experiment runs.

## Setup

Use Python 3.10 or newer from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

## Game API for the UI

`src` is on the Python path when running `pytest` (see `pytest.ini`). For an
interactive run, set `PYTHONPATH=src` or add `src` to the application path.

```python
from game.state import GameState
from game.history import GameHistory
from game.moves import legal_moves, is_legal_move
from ai import easy_move, medium_move, hard_move
from persistence import save_game, load_game

state = GameState.new()                   # 9x9, two players, 10 walls each
history = GameHistory(state)
move = hard_move(state)                   # a legal tuple, state unchanged
history.play(move)                        # validates and applies the move
history.undo()
history.redo()
save_game(state, "save.json")
state = load_game("save.json")

four_player = GameState.new(players=4)    # 9x9, five walls per player
custom = GameState.new(size=7, walls=6)   # optional custom board
```

Pawn moves use `("move", row, col)`; wall moves use
`("wall", "H" or "V", row, col)`. `state.current` is the player to move,
`state.pawns` holds `(row, col)` squares, and `state.walls_left` gives each
player's stock. `state.winner()` returns a player index or `None`.
`GameHistory.play()` rejects illegal moves. The AI supports two-player games;
the four-player bonus is a human mode. A loaded save restores the position but
starts a fresh undo/redo history.

## AI design

- Easy follows a shortest path to the goal.
- Medium runs fixed-depth minimax at depth 3 by default.
- Hard runs alpha-beta with iterative deepening. It keeps the best completed
  iteration and a legal fallback, and stops search before the two-second limit.
- Evaluation weights are path difference 20, wall stock difference 3, and pawn
  mobility difference 1. A win/loss has a much larger terminal score.
- Move ordering prioritizes a known best move, goal-reaching pawn moves,
  progress, and walls that lengthen the opponent's path. Search examines pawn
  moves and legal walls touching one shortest opponent path. This selective
  wall set keeps depth-3 search practical; human play allows every legal wall.
- Hard search uses a transposition table with exact, lower, and upper bounds.
  This is the AI bonus feature.

## Experiments

Run these from the repository root with `PYTHONPATH=src`:

```powershell
$env:PYTHONPATH = "src"
python -m experiments.tournament --games 50
python -m experiments.chart
python -m experiments.pruning_bench --positions 20
python -m experiments.depth_stats --positions 20
python -m experiments.table_bench --positions 20
python -m experiments.weight_study --positions 100
```

Tournament sides alternate. The scripts write JSON or CSV files to
`experiments/results/`. Use the recorded numbers in the report; strength
targets are not assumed. Tournament runs can take a long time because each
Hard move may use nearly two seconds and each Medium move searches depth 3.

## Bonus features

The engine supports save/load, undo/redo, custom size and wall counts, and a
four-player human game. The UI branch must expose controls for these features
after integration. Transposition table impact can be compared with plain
alpha-beta using `experiments.table_bench`.

