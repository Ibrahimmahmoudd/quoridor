"""Board drawing and mouse hit-testing for the Quoridor GUI.

This is pure view code. It reads a game state through a few attributes
(size, pawns, walls, current) and draws it. It never modifies the state and
imports nothing from game/ or ai/, so it keeps working if the engine changes.

Conventions shared with the rest of the project:
  * a cell is (row, col), with (0, 0) at the top-left;
  * a wall is (orient, row, col), anchored at the 2x2 block of cells whose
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
# Blue, red, purple, teal: players 0..3 (the last two only exist in four-player games).
PLAYER_COLORS = [(66, 135, 245), (232, 78, 78), (160, 96, 214), (0, 150, 150)]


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

    # ----- hit-testing ----------------------------------------------------

    def hit_test(self, pos, junction_orient="H"):
        """Translate a mouse position into what the player is pointing at.

        Returns ("cell", row, col), ("wall", orient, row, col) or None.
        The pointer over a horizontal groove means an "H" wall, over a
        vertical groove a "V" wall. Where the two grooves cross (a corner)
        both orientations are possible, so `junction_orient` decides.
        """
        rx, ry = pos[0] - self.ox, pos[1] - self.oy
        if not (0 <= rx < self.board_px and 0 <= ry < self.board_px):
            return None
        col, cx = divmod(rx, self.pitch)
        row, cy = divmod(ry, self.pitch)
        in_col_groove = cx >= self.cell
        in_row_groove = cy >= self.cell
        if not in_col_groove and not in_row_groove:
            return ("cell", row, col)
        if in_row_groove and in_col_groove:
            orient = junction_orient
        else:
            orient = "H" if in_row_groove else "V"
        if orient == "H":
            return ("wall", "H", row, self._nearest_groove(rx))
        return ("wall", "V", self._nearest_groove(ry), col)

    def _nearest_groove(self, offset):
        """Index of the groove whose centre is closest to `offset` pixels.

        A wall spans two cells, so it is centred on a groove: this snaps the
        wall to the pair of cells the pointer is closest to.
        """
        k = math.floor((offset - self.cell - self.gap / 2) / self.pitch + 0.5)
        return max(0, min(self.size - 2, k))

    # ----- drawing --------------------------------------------------------

    def draw(self, surface, state, hints=(), preview=None):
        """Draw the board.

        hints   -- iterable of (row, col) squares the pawn may move to
        preview -- None or (orient, row, col, is_legal) for the wall ghost
        """
        pygame.draw.rect(surface, COLORS["slot"], self.rect.inflate(14, 14),
                         border_radius=8)
        for r in range(self.size):
            for c in range(self.size):
                pygame.draw.rect(surface, COLORS["cell"],
                                 self.cell_rect(r, c), border_radius=6)

        for r, c in hints:
            rect = self.cell_rect(r, c)
            _blend_rect(surface, rect, (*COLORS["hint"], 110), radius=6)
            _blend_circle(surface, rect.center, max(4, int(self.cell * 0.14)),
                          (*COLORS["hint"], 230))

        for orient, r, c in state.walls:
            pygame.draw.rect(surface, COLORS["wall"],
                             self.wall_rect(orient, r, c), border_radius=3)

        if preview is not None:
            orient, r, c, ok = preview
            color = COLORS["ok"] if ok else COLORS["bad"]
            _blend_rect(surface, self.wall_rect(orient, r, c), (*color, 180),
                        radius=3)

        radius = int(self.cell * 0.36)
        for i, (r, c) in enumerate(state.pawns):
            center = self.cell_rect(r, c).center
            if i == state.current:  # white ring marks whose turn it is
                pygame.draw.circle(surface, (255, 255, 255), center, radius + 3)
            pygame.draw.circle(surface, PLAYER_COLORS[i], center, radius)
            label = self.font.render(str(i + 1), True, (255, 255, 255))
            surface.blit(label, label.get_rect(center=center))
