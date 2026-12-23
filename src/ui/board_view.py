"""Board drawing and mouse hit-testing for the Quoridor GUI.

Conventions shared with the rest of the project:
   a cell is (row, col), with (0, 0) at the top-left;
   a wall is (orient, row, col), anchored at the 2x2 block of cells whose
    top-left cell is (row, col):
        "H" lies on the edge below row `row`, covering columns col and col+1
        "V" lies on the edge right of column `col`, covering rows row and row+1
"""
import math

import pygame

# One shared palette for every UI file (menus.py imports it from here).
COLORS = {
    "bg": (30, 32, 38),
    "panel": (42, 45, 54),
    "panel_edge": (66, 70, 82),
    "slot": (82, 62, 46),
    "cell": (226, 201, 155),
    "wall": (236, 140, 38),
    "hint": (70, 190, 110),
    "ok": (90, 200, 120),
    "bad": (225, 80, 80),
    "text": (236, 236, 240),
    "muted": (160, 164, 176),
    "disabled": (104, 108, 120),
    "accent": (66, 135, 245),
    "button": (62, 66, 80),
    "button_hover": (82, 87, 104),
    "warn": (240, 180, 70),
}
PLAYER_COLORS = [(66, 135, 245), (232, 78, 78)]


def _blend_rect(surface, rect, rgba, radius=0):
    """Draw a translucent rectangle (pygame.draw alone ignores alpha)."""
    tmp = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(tmp, rgba, tmp.get_rect(), border_radius=radius)
    surface.blit(tmp, rect.topleft)


def _blend_circle(surface, center, radius, rgba):
    """Draw a translucent filled circle."""
    tmp = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    pygame.draw.circle(tmp, rgba, (radius, radius), radius)
    surface.blit(tmp, (center[0] - radius, center[1] - radius))


class BoardView:
    """Geometry, drawing and hit-testing for one board size."""

    def __init__(self, size=9, board_px=560, origin=(30, 30)):
        self.size = size
        self.ox, self.oy = origin
        # Wall grooves are ~23% as wide as a cell; derive both from board_px
        # so any board size (bonus: custom sizes) fits the same window area.
        self.cell = int(board_px / (size + 0.23 * (size - 1)))
        self.gap = max(6, int(self.cell * 0.23))
        self.pitch = self.cell + self.gap
        self.board_px = size * self.cell + (size - 1) * self.gap
        self.rect = pygame.Rect(self.ox, self.oy, self.board_px, self.board_px)
        self.font = pygame.font.SysFont(None, int(self.cell * 0.6))

    # ----- geometry -------------------------------------------------------

    def cell_rect(self, row, col):
        return pygame.Rect(self.ox + col * self.pitch,
                           self.oy + row * self.pitch, self.cell, self.cell)

    def wall_rect(self, orient, row, col):
        """Pixel rectangle covered by a wall (two cells plus the groove)."""
        x = self.ox + col * self.pitch
        y = self.oy + row * self.pitch
        span = 2 * self.cell + self.gap
        if orient == "H":
            return pygame.Rect(x, y + self.cell, span, self.gap)
        return pygame.Rect(x + self.cell, y, self.gap, span)

