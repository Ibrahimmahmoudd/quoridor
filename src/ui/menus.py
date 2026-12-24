"""Menu screen and HUD widgets for the Quoridor GUI.

Contains the main menu (mode / AI level / side / board size / walls), the side
panel shown during a game (turn, walls left, messages, buttons) and the winner
banner.

Depends only on pygame and on the palette in board_view.py. It reads three
things from a game state, `current`, `pawns` and `walls_left`, and nothing else.
"""
from collections import namedtuple

import pygame

from ui.board_view import COLORS, PLAYER_COLORS

MODE_HVH = "hvh"   # Human vs Human on the same computer
MODE_HVC = "hvc"   # Human vs Computer
MODE_4P = "4p"     # four humans on the same computer
LEVELS = ("easy", "medium", "hard")
BOARD_SIZES = (5, 7, 9, 11)
# None means "the engine's default": 10 walls each, or 5 each with four players.
WALL_CHOICES = (None, 5, 10, 15)
DEFAULT_SIZE = 9
DEFAULT_WALLS = None
# Where each player has to go, in player order (four-player games use all four).
GOALS = ("top edge", "bottom edge", "right edge", "left edge")

# Everything the game needs to know from the menu.
GameConfig = namedtuple("GameConfig", "mode level human_player size walls")


def player_count(mode):
    """Number of pawns on the board for a game mode."""
    return 4 if mode == MODE_4P else 2


# ----- small helpers ------------------------------------------------------

def make_fonts():
    """Create the fonts once (pygame must already be initialised)."""
    return {
        "title": pygame.font.SysFont(None, 72),
        "big": pygame.font.SysFont(None, 36),
        "normal": pygame.font.SysFont(None, 26),
        "small": pygame.font.SysFont(None, 20),
        "tiny": pygame.font.SysFont(None, 18),
    }


def draw_text(surface, text, font, color, pos, anchor="topleft"):
    """Render text with `anchor` (any pygame.Rect attribute) placed at pos."""
    img = font.render(text, True, color)
    rect = img.get_rect(**{anchor: pos})
    surface.blit(img, rect)
    return rect


def wrap_text(text, font, max_width):
    """Split text into lines that fit in max_width pixels."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if font.size(trial)[0] <= max_width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


class Button:
    """A rectangular button. Selected buttons act as toggle choices."""

    def __init__(self, rect, label):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.selected = False
        self.enabled = True

    def hit(self, pos):
        return self.enabled and self.rect.collidepoint(pos)

    def draw(self, surface, font, mouse_pos):
        if not self.enabled:
            fill, text = COLORS["panel"], COLORS["disabled"]
        elif self.selected:
            fill, text = COLORS["accent"], (255, 255, 255)
        elif self.rect.collidepoint(mouse_pos):
            fill, text = COLORS["button_hover"], COLORS["text"]
        else:
            fill, text = COLORS["button"], COLORS["text"]
        pygame.draw.rect(surface, fill, self.rect, border_radius=8)
        draw_text(surface, self.label, font, text, self.rect.center, "center")


def _centered_row(window_w, y, width, height, items, gap=16):
    """Lay out (value, label) items as a centred row of equal buttons."""
    total = len(items) * width + (len(items) - 1) * gap
    x = (window_w - total) // 2
    row = []
    for value, label in items:
        row.append((value, Button((x, y, width, height), label)))
        x += width + gap
    return row


# ----- main menu ----------------------------------------------------------

class MainMenu:
    """Start screen. handle_event() returns a GameConfig when START is hit."""

    ROW_TOP = 140      # y of the first row's title
    ROW_STEP = 78      # distance between rows

    # (title, attribute it sets, button width, options, only used vs the computer)
    ROWS = (
        ("Game mode", "mode", 200,
         ((MODE_HVH, "Human vs Human"), (MODE_HVC, "Human vs Computer"),
          (MODE_4P, "4 players (local)")), False),
        ("Computer level", "level", 140,
         tuple((level, level.title()) for level in LEVELS), True),
        ("You play", "human_player", 220,
         ((0, "Play first (blue)"), (1, "Play second (red)")), True),
        ("Board size", "size", 100,
         tuple((n, f"{n} x {n}") for n in BOARD_SIZES), False),
        ("Walls per player (default: 10, or 5 with four players)", "walls", 100,
         tuple((n, "Default" if n is None else str(n)) for n in WALL_CHOICES),
         False),
    )

    def __init__(self, window_size, fonts):
        self.width = window_size[0]
        self.fonts = fonts
        self.mode = MODE_HVC
        self.level = "medium"
        self.human_player = 0
        self.size = DEFAULT_SIZE
        self.walls = DEFAULT_WALLS
        self.rows = []   # (title, attribute, title y, buttons, computer_only)
        for index, (title, attr, width, options, computer_only) in enumerate(self.ROWS):
            title_y = self.ROW_TOP + index * self.ROW_STEP
            buttons = _centered_row(self.width, title_y + 26, width, 40, options)
            self.rows.append((title, attr, title_y, buttons, computer_only))
        (self.mode_btns, self.level_btns, self.side_btns,
         self.size_btns, self.wall_btns) = (row[3] for row in self.rows)
        start_y = self.ROW_TOP + len(self.rows) * self.ROW_STEP + 8
        self.start_btn = Button((self.width // 2 - 120, start_y, 240, 52), "START")
        self.hint_y = start_y + 68

    def _config(self):
        return GameConfig(self.mode, self.level, self.human_player,
                          self.size, self.walls)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
            return self._config()
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return None
        for _, attr, _, buttons, _ in self.rows:
            for value, btn in buttons:
                if btn.hit(event.pos):
                    setattr(self, attr, value)
        if self.start_btn.hit(event.pos):
            return self._config()
        return None

    def draw(self, surface):
        fonts = self.fonts
        mouse = pygame.mouse.get_pos()
        cx = self.width // 2
        draw_text(surface, "QUORIDOR", fonts["title"], COLORS["text"],
                  (cx, 34), "midtop")
        draw_text(surface, "Board game with classical AI opponents",
                  fonts["small"], COLORS["muted"], (cx, 100), "midtop")

        for title, attr, title_y, buttons, computer_only in self.rows:
            enabled = not computer_only or self.mode == MODE_HVC
            color = COLORS["muted"] if enabled else COLORS["disabled"]
            draw_text(surface, title, fonts["normal"], color, (cx, title_y), "midtop")
            current = getattr(self, attr)
            for value, btn in buttons:
                btn.selected = value == current
                btn.enabled = enabled
                btn.draw(surface, fonts["normal"], mouse)
        self.start_btn.draw(surface, fonts["big"], mouse)
        draw_text(surface, "Enter = start    Esc = quit", fonts["small"],
                  COLORS["muted"], (cx, self.hint_y), "midtop")


# ----- in-game side panel -------------------------------------------------

HELP_LINES = (
    "Click a green square to move",
    "Click a groove to place a wall",
    "Space / right-click: flip corner wall",
    "Z undo  Y redo  N reset  S save  L load",
)


class SidePanel:
    """Turn indicator, a card per player, messages and the action buttons.

    handle_event() returns "save", "load", "undo", "redo", "reset", "menu"
    or None.
    """

    def __init__(self, rect, fonts):
        self.rect = pygame.Rect(rect)
        self.fonts = fonts
        x, y, w, h = self.rect
        half = (w - 10) // 2

        def pair(row, left, right):         # row 0 is the bottom row
            top = y + h - 36 - row * 42
            return [(left[0], Button((x, top, half, 36), left[1])),
                    (right[0], Button((x + half + 10, top, half, 36), right[1]))]

        self.buttons = (pair(2, ("save", "Save (S)"), ("load", "Load (L)"))
                        + pair(1, ("undo", "Undo (Z)"), ("redo", "Redo (Y)"))
                        + pair(0, ("reset", "Reset (N)"), ("menu", "Menu (Esc)")))
        self._by_action = dict(self.buttons)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for action, btn in self.buttons:
                if btn.hit(event.pos):
                    return action
        return None

    def draw(self, surface, state, *, names, goals, subtitle, headline,
             headline_color, message, message_color, can_undo, can_redo):
        fonts = self.fonts
        x, y, w, _ = self.rect
        mouse = pygame.mouse.get_pos()

        draw_text(surface, "QUORIDOR", fonts["big"], COLORS["text"], (x, y))
        draw_text(surface, subtitle, fonts["small"], COLORS["muted"],
                  (x, y + 34))

        # Turn indicator / winner line.
        box = pygame.Rect(x, y + 58, w, 56)
        pygame.draw.rect(surface, COLORS["panel"], box, border_radius=8)
        pygame.draw.rect(surface, headline_color, (box.x, box.y, 8, box.h),
                         border_top_left_radius=8, border_bottom_left_radius=8)
        draw_text(surface, headline, fonts["normal"], COLORS["text"],
                  (box.x + 22, box.centery), "midleft")

        # One card per player: colour, name, walls left and goal. Four-player
        # games use smaller cards so everything still fits.
        players = len(state.pawns)
        compact = players > 2
        card_h, step = (44, 50) if compact else (58, 64)
        name_dy, icon_dy, icon_h = (13, 28, 9) if compact else (18, 36, 14)
        for i in range(players):
            card = pygame.Rect(x, y + 128 + i * step, w, card_h)
            pygame.draw.rect(surface, COLORS["panel"], card, border_radius=8)
            if i == state.current:
                pygame.draw.rect(surface, PLAYER_COLORS[i], card, 2,
                                 border_radius=8)
            line_y = card.y + name_dy
            pygame.draw.circle(surface, PLAYER_COLORS[i], (card.x + 20, line_y), 8)
            draw_text(surface, names[i], fonts["normal"], COLORS["text"],
                      (card.x + 36, line_y), "midleft")
            left = state.walls_left[i]
            draw_text(surface, f"Walls: {left}", fonts["small"],
                      COLORS["muted"], (card.right - 12, line_y), "midright")
            icon_y = card.y + icon_dy
            draw_text(surface, f"goal: {goals[i]}", fonts["tiny"],
                      COLORS["muted"], (card.right - 12, icon_y + icon_h // 2),
                      "midright")
            icon_step = min(16, max(4, (w - 130) // max(left, 1)))
            for k in range(left):
                pygame.draw.rect(surface, COLORS["wall"],
                                 (card.x + 14 + k * icon_step, icon_y,
                                  max(3, icon_step - 4), icon_h), border_radius=2)

        # Game messages (invalid move, illegal wall, ...), then the controls.
        line_y = y + 128 + players * step + 8
        for line in wrap_text(message, fonts["small"], w):
            draw_text(surface, line, fonts["small"], message_color, (x, line_y))
            line_y += 20
        line_y = y + 128 + players * step + 8 + 52
        for text in HELP_LINES:
            for line in wrap_text(text, fonts["tiny"], w):
                draw_text(surface, line, fonts["tiny"], COLORS["muted"],
                          (x, line_y))
                line_y += 18

        self._by_action["undo"].enabled = can_undo
        self._by_action["redo"].enabled = can_redo
        for _, btn in self.buttons:
            btn.draw(surface, fonts["small"], mouse)


def draw_banner(surface, rect, title, subtitle, fonts):
    """Dim `rect` and show a centred announcement (used for the winner)."""
    shade = pygame.Surface(rect.size, pygame.SRCALPHA)
    shade.fill((0, 0, 0, 150))
    surface.blit(shade, rect.topleft)
    box = pygame.Rect(0, 0, int(rect.w * 0.8), 120)
    box.center = rect.center
    pygame.draw.rect(surface, COLORS["panel"], box, border_radius=12)
    pygame.draw.rect(surface, COLORS["accent"], box, 3, border_radius=12)
    draw_text(surface, title, fonts["big"], COLORS["text"],
              (box.centerx, box.y + 40), "center")
    draw_text(surface, subtitle, fonts["small"], COLORS["muted"],
              (box.centerx, box.y + 82), "center")
