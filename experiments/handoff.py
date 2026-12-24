"""Build the teammate briefing from the experiment files (requires ReportLab)."""
import csv
import json
from pathlib import Path
from statistics import mean

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                               Table, TableStyle)
from reportlab.graphics.shapes import Drawing, Rect, String

root = Path(__file__).resolve().parents[1]
results = root / "experiments/results"
final = results / "tournament.json"
data = json.loads((final if final.exists() else results / "tournament.progress.json").read_text())
played = sum(len(m["records"]) for m in data["matches"])
out = root / "docs/report/AI-teammate-brief.pdf"
out.parent.mkdir(parents=True, exist_ok=True)
story = []
ink = colors.HexColor("#17334a")
teal = colors.HexColor("#087c73")


def paragraph(value, size=11, color=ink, bold=False):
    style = ParagraphStyle("body", fontName="Helvetica-Bold" if bold else "Helvetica",
                           fontSize=size, leading=size*1.38, textColor=color, spaceAfter=8)
    story.append(Paragraph(value, style))


def page(title, subtitle):
    if story:
        story.append(PageBreak())
    paragraph("CSE472s   /   CLASSICAL AI   /   TEAM NOTES", 9, teal, True)
    paragraph(title, 23, ink, True)
    paragraph(subtitle, 12)


def heading(value):
    story.append(Spacer(1, 5))
    paragraph(value, 14, teal, True)


def table(rows, widths):
    obj = Table(rows, colWidths=widths, hAlign="LEFT")
    obj.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), ink), ("TEXTCOLOR",(0,0),(-1,0), colors.white),
        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"), ("FONTSIZE",(0,0),(-1,-1),10),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor("#eef5f4"),colors.white]),
        ("TOPPADDING",(0,0),(-1,-1),7), ("BOTTOMPADDING",(0,0),(-1,-1),7)]))
    story.extend([obj, Spacer(1,10)])


page("AI implementation and results", f"Teammate briefing for the final report | feat/ai | {played} of 200 tournament games recorded")
paragraph("The two-player engine supplies legal actions. Three classical agents select from them. The tests cover rules and search behavior, while the tournament measures playing strength under the specified time budget.")
heading("Tournament scorecard")
rows = [["Match (A / B)", "Played", "A wins", "B wins", "Draws", "B win %"]]
for match in data["matches"]:
    a,b = match["pair"]
    records = match["records"]
    n = len(records)
    aw,bw = [sum(r["winner"] == p for r in records) for p in (a,b)]
    rows.append([f"{a} / {b}",f"{n}/50",str(aw),str(bw),str(n-aw-bw),f"{bw/n:.0%}" if n else "-"])
table(rows,[145,65,65,65,65,70])
paragraph("Percentages use every recorded game, including draws. Rows below 50 are interim observations. Hard's strength targets are 70% against greedy Easy and 90% against Random.")
heading("Win rate of the second named agent")
drawing = Drawing(470,102)
for i,row in enumerate(rows[1:]):
    y = 80-23*i
    drawing.add(String(0,y,row[0],fontName="Helvetica",fontSize=10))
    drawing.add(Rect(112,y-1,255,10,fillColor=colors.HexColor("#e1e9ea"),strokeColor=None))
    if row[-1] != "-":
        drawing.add(Rect(112,y-1,255*int(row[-1][:-1])/100,10,fillColor=teal,strokeColor=None))
    drawing.add(String(378,y,row[-1],fontName="Helvetica",fontSize=10))
story.append(drawing)
heading("How to interpret repeated games")
paragraph("All matches start on the standard board. Sides alternate, giving each agent 25 starts in a completed pairing. Easy and Medium are deterministic. Medium won both side assignments against Easy: 23 moves when starting and 32 when playing second. The 50 wins repeat these two trajectories.")
paragraph("Random samples uniformly from legal actions, including walls. Hard's completed depth can vary with machine load. Each game has a 200-move cap; a game without a winner at that point is recorded as a draw.")

page("How a move is chosen", "From legal board actions to a decision under a time limit")
heading("Game state and shortest paths")
paragraph("Two pawns start at opposite edges of a 9 by 9 board with ten walls each. A turn moves a pawn or places a wall. The rules handle adjacent-pawn jumps, diagonal detours when a straight jump is blocked, wall length, overlap and crossing. BFS checks that each player can still reach a goal square after a wall placement.")
paragraph("The path calculation treats pawns as temporary obstacles and ignores them when measuring wall-only distance. Legal pawn movement accounts for them. Search applies a candidate action, explores the resulting position, then undoes it before evaluating the next action.")
heading("Three difficulty levels")
paragraph("<b>Easy.</b> Enumerate legal pawn destinations. Pick the destination with the shortest remaining BFS distance. Ties use the generator's order. Easy supplies the greedy baseline.")
paragraph("<b>Medium.</b> Minimax looks ahead three individual moves by default. At our turns it maximizes our evaluation; at opposing turns it minimizes it. Both players can move a pawn or place a candidate wall.")
paragraph("<b>Hard.</b> Alpha-beta pruning skips descendants that cannot improve the choice. Iterative deepening finishes depth 1 before starting depth 2, and so on. It keeps the best fully completed iteration. A legal pawn move is available before the search starts. The default two-second budget reserves 0.15 seconds for returning the result.")
heading("Search assumptions")
paragraph("The engine generates every legal action. Medium and Hard narrow the wall candidates to those touching one chosen shortest opponent path. That makes depth 3 feasible but can miss a useful preventive wall. Move ordering changes which branches are examined first. A transposition table reuses exact values and lower or upper bounds from repeated positions.")
heading("Hand-designed evaluation")
paragraph("<b>20 x (opponent distance - own distance) + 3 x (own walls - opponent walls) + 1 x (own mobility - opponent mobility).</b> Mobility counts legal pawn destinations. Distances favor progress, reserve walls retain future options, and mobility breaks close decisions. Wins and losses score +100,000 and -100,000. The weights are design choices.")
paragraph("Weight example: in seeded position 7 at depth 1, player 1 chose a horizontal wall at (7, 4). Increasing the wall-stock weight from 3 to 50 changed the choice to a pawn move to (1, 4). Spending a wall now costs more in the evaluation. Coordinates are zero-based (row, column).")

page("Search measurements", "Seed 472 | standard board | reproducible position samples")
def read_csv(name):
    with (results / name).open() as stream:
        return list(csv.DictReader(stream))

p = read_csv("pruning.csv")
a,b = [mean(int(r[key]) for r in p) for key in ("minimax_nodes","alphabeta_nodes")]
heading("Pruning at the same depth")
table([["Search", "Depth", "Positions", "Mean nodes/move"],
       ["Minimax",3,len(p),f"{a:,.2f}"],["Plain alpha-beta",3,len(p),f"{b:,.2f}"]],[170,65,85,145])
paragraph(f"Plain alpha-beta visited {1-b/a:.2%} fewer nodes across these positions. Both searches used the same candidate moves, ordering and evaluation. The benchmark disables the transposition table and checks that both scores agree at every position. Node counts cover search visits below the root.")
heading("Hard under its time budget")
depth = read_csv("depth.csv")
times = [float(r["elapsed"]) for r in depth]
paragraph(f"Across {len(depth)} positions, mean completed depth was {mean(int(r['depth']) for r in depth):.2f}. Mean move time was {mean(times):.3f} seconds, and the slowest observed move took {max(times):.3f} seconds. These measurements reflect this machine and its load during the run. The depth statistic excludes the interrupted iteration.")
heading("Bonus: transposition table")
t = read_csv("table.csv")
plain, cached = [mean(int(r[key]) for r in t) for key in ("plain_nodes","table_nodes")]
paragraph(f"With the same depth ({t[0]['depth']}) and positions ({len(t)}), alpha-beta averaged {plain:,.2f} nodes without the table and {cached:,.2f} with it. Relative change in nodes saved: {1-cached/plain:.2%}. Both runs produced equal scores. This measures node visits; it does not measure elapsed-time savings.")
heading("Other bonus features")
paragraph("The engine supports custom sizes and wall counts, JSON save/load, undo/redo, and four-player local human games with goals on four edges. A four-player default board gives five walls per player. Saved files preserve the board, turn and wall stocks. A load starts fresh undo history. The computer opponents support the two-player game.")

page("Verification and handoff", "Evidence to keep with the final submission")
heading("Checks performed")
paragraph("The full local suite passed: 95 tests in 9.47 seconds after the two experiment fixes. Coverage includes pawn jumps, wall legality, BFS paths, exact apply/undo, legal AI output, fixed-depth score agreement, and bonus behavior. An additional one-move winning position recorded one move and the correct winner.")
paragraph("The corrected tournament counts only moves actually applied. The corrected pruning benchmark disables the transposition table. Per-position CSV files and per-game records retain the evidence behind the averages.")
heading("Files to cite or inspect")
for file,desc in [
("src/game/","Board state, rule checks, BFS, legal and candidate moves, history."),
("src/ai/","Greedy, minimax, alpha-beta, iterative deepening, evaluation and move ordering."),
("src/persistence/save_load.py","Position validation and JSON serialization."),
("experiments/results/","pruning.csv, depth.csv, table.csv and weight_example.json. Completed tournament output is tournament.json; tournament.progress.json is a checkpoint."),
("tests/ and README.md","Automated checks, setup instructions and UI integration examples.")]:
    paragraph(f"<b>{file}</b>  {desc}")
heading("Reproduce from PowerShell")
for cmd in [r".\.venv\Scripts\python.exe -m pytest -q", '$env:PYTHONPATH = "src"',
            r".\.venv\Scripts\python.exe -m experiments.tournament --games 50",
            r".\.venv\Scripts\python.exe -m experiments.pruning_bench --positions 20",
            r".\.venv\Scripts\python.exe -m experiments.depth_stats --positions 20",
            r".\.venv\Scripts\python.exe -m experiments.table_bench --depth 3"]:
    paragraph(cmd,9)
paragraph("For the final submission, use completed 50-game rows for strength claims. Confirm the GUI features on the merged UI branch and supply screenshots, team details and the demo link there.")

def footer(canvas, doc):
    canvas.setFont("Helvetica",9)
    canvas.setFillColor(ink)
    canvas.drawString(48,32,"Quoridor   /   AI implementation notes")
    canvas.drawRightString(A4[0]-48,32,str(doc.page))

tmp = out.with_suffix(".tmp")
SimpleDocTemplate(str(tmp),pagesize=A4,leftMargin=48,rightMargin=48,topMargin=42,
                  bottomMargin=48,title="Quoridor: AI implementation and results").build(
                      story,onFirstPage=footer,onLaterPages=footer)
tmp.replace(out)
print(out)
