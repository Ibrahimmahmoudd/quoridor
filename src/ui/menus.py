"""Menu screen and HUD widgets for the Quoridor GUI.

Contains the main menu (mode / AI level / side), the side panel shown during
a game (turn, walls left, messages, buttons) and the winner banner.

Depends only on pygame and on the palette in board_view.py. It reads two
things from a game state, `current` and `walls_left`, and nothing else.
"""
from collections import namedtuple

import pygame

from ui.board_view import COLORS, PLAYER_COLORS

MODE_HVH = "hvh"   # Human vs Human on the same computer
MODE_HVC = "hvc"   # Human vs Computer
LEVELS = ("easy", "medium", "hard")
DEFAULT_SIZE = 9
DEFAULT_WALLS = 10

# Everything the game needs to know from the menu.
GameConfig = namedtuple("GameConfig", "mode level human_player size walls")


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


def _centered_row(window_w, y, width, height, items):
    """Lay out (value, label) items as a centred row of equal buttons."""
    gap = 20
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

    def __init__(self, window_size, fonts):
        self.width = window_size[0]
        self.fonts = fonts
        self.mode = MODE_HVC
        self.level = "medium"
        self.human_player = 0
        w = self.width
        self.mode_btns = _centered_row(
            w, 210, 220, 46,
            [(MODE_HVH, "Human vs Human"), (MODE_HVC, "Human vs Computer")])
        self.level_btns = _centered_row(
            w, 305, 140, 46, [(lv, lv.title()) for lv in LEVELS])
        self.side_btns = _centered_row(
            w, 400, 220, 46,
            [(0, "Play first (blue)"), (1, "Play second (red)")])
        self.start_btn = Button((w // 2 - 120, 500, 240, 56), "START")

    def _config(self):
        return GameConfig(self.mode, self.level, self.human_player,
                          DEFAULT_SIZE, DEFAULT_WALLS)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
            return self._config()
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return None
        for value, btn in self.mode_btns:
            if btn.hit(event.pos):
                self.mode = value
        for value, btn in self.level_btns:
            if btn.hit(event.pos):
                self.level = value
        for value, btn in self.side_btns:
            if btn.hit(event.pos):
                self.human_player = value
        if self.start_btn.hit(event.pos):
            return self._config()
        return None

    def draw(self, surface):
        fonts = self.fonts
        mouse = pygame.mouse.get_pos()
        cx = self.width // 2
        draw_text(surface, "QUORIDOR", fonts["title"], COLORS["text"],
                  (cx, 70), "midtop")
        draw_text(surface, "Two-player board game with classical AI",
                  fonts["small"], COLORS["muted"], (cx, 135), "midtop")

        vs_computer = self.mode == MODE_HVC
        sections = (
            ("Game mode", 183, self.mode_btns, self.mode, True),
            ("Computer level", 278, self.level_btns, self.level, vs_computer),
            ("You play", 373, self.side_btns, self.human_player, vs_computer),
        )
        for title, y, buttons, current, enabled in sections:
            color = COLORS["muted"] if enabled else COLORS["disabled"]
            draw_text(surface, title, fonts["normal"], color, (cx, y), "midtop")
            for value, btn in buttons:
                btn.selected = value == current
                btn.enabled = enabled
                btn.draw(surface, fonts["normal"], mouse)
        self.start_btn.draw(surface, fonts["big"], mouse)
        draw_text(surface, "Enter = start    Esc = quit", fonts["small"],
                  COLORS["muted"], (cx, 580), "midtop")


# ----- in-game side panel -------------------------------------------------

HELP_LINES = (
    "Click a green square to move.",
    "Click a groove between squares to place a wall.",
    "Space or right-click flips a wall at a corner.",
    "Z undo   Y redo   N reset   Esc menu",
)


class SidePanel:
    """Turn indicator, walls left, messages and the four action buttons.

    handle_event() returns "undo", "redo", "reset", "menu" or None.
    """

    def __init__(self, rect, fonts):
        self.rect = pygame.Rect(rect)
        self.fonts = fonts
        x, y, w, h = self.rect
        bw = (w - 10) // 2
        self.undo_btn = Button((x, y + h - 90, bw, 40), "Undo (Z)")
        self.redo_btn = Button((x + bw + 10, y + h - 90, bw, 40), "Redo (Y)")
        self.buttons = [
            ("undo", self.undo_btn),
            ("redo", self.redo_btn),
            ("reset", Button((x, y + h - 40, bw, 40), "Reset (N)")),
            ("menu", Button((x + bw + 10, y + h - 40, bw, 40), "Menu (Esc)")),
        ]

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for action, btn in self.buttons:
                if btn.hit(event.pos):
                    return action
        return None

    def draw(self, surface, state, *, names, subtitle, headline,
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

        # One card per player: colour, name, and a wall icon per wall left.
        for i in (0, 1):
            card = pygame.Rect(x, y + 128 + i * 76, w, 66)
            pygame.draw.rect(surface, COLORS["panel"], card, border_radius=8)
            if i == state.current:
                pygame.draw.rect(surface, PLAYER_COLORS[i], card, 2,
                                 border_radius=8)
            pygame.draw.circle(surface, PLAYER_COLORS[i],
                               (card.x + 22, card.y + 20), 9)
            draw_text(surface, names[i], fonts["normal"], COLORS["text"],
                      (card.x + 40, card.y + 20), "midleft")
            left = state.walls_left[i]
            draw_text(surface, f"Walls: {left}", fonts["small"],
                      COLORS["muted"], (card.right - 12, card.y + 20),
                      "midright")
            step = min(16, (w - 28) // max(left, 1))
            for k in range(left):
                pygame.draw.rect(surface, COLORS["wall"],
                                 (card.x + 14 + k * step, card.y + 38,
                                  max(4, step - 6), 20), border_radius=2)

        # Game messages (invalid move, illegal wall, ...).
        line_y = y + 292
        for line in wrap_text(message, fonts["small"], w):
            draw_text(surface, line, fonts["small"], message_color,
                      (x, line_y))
            line_y += 22

        # Controls reminder.
        line_y = y + 366
        for text in HELP_LINES:
            for line in wrap_text(text, fonts["tiny"], w):
                draw_text(surface, line, fonts["tiny"], COLORS["muted"],
                          (x, line_y))
                line_y += 18

        self.undo_btn.enabled = can_undo
        self.redo_btn.enabled = can_redo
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
