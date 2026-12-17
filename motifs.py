"""
QiyamBreak - Visual Motifs
Everything geometric about the app, drawn with QPainter:

- StarPattern    8-point-star tessellation + soft radial glow (the backdrop)
- CountdownRing  animated progress ring with heartbeat pulse + completion state
- Icons          crisp drawn icons (crescent, star, leaf, drop, breath rings…)
                 replacing emoji in the premium UI

All vector-drawn: scales to any DPI, themable, zero image assets,
survives PyInstaller single-file builds.
"""

from __future__ import annotations

import math
import time
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF, QPainterPath,
    QRadialGradient, QLinearGradient,
)
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import pyqtSignal

from fonts import latin_family


# ── Colour helpers ────────────────────────────────────────────────────────────

def _c(color: str, alpha: int = 255) -> QColor:
    """Parse '#rrggbb' (or named color) → QColor with alpha."""
    q = QColor(color)
    if not q.isValid():
        q = QColor(color if color.startswith("#") else "#888888")
    q.setAlpha(alpha)
    return q


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    """Blend two colors: t=0 → a, t=1 → b (preserves a's alpha)."""
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
        a.alpha(),
    )


# ── 8-point star geometry (khatam) ───────────────────────────────────────────

def _octagram(cx: float, cy: float, r_out: float) -> QPainterPath:
    """Filled 8-point star as a path (two overlapping squares, even-odd union)."""
    path = QPainterPath()
    for i in range(16):
        ang = math.pi / 8 * i - math.pi / 2
        rr = r_out if i % 2 == 0 else r_out * 0.5
        pt = QPointF(cx + rr * math.cos(ang), cy + rr * math.sin(ang))
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    return path


def _star_squares(painter: QPainter, cx: float, cy: float, r: float,
                  color: QColor, line_w: float = 1.0) -> None:
    """Outline of two overlapping squares — the classic khatam motif."""
    pen = QPen(color, line_w)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for rot in (0.0, math.pi / 8):
        poly = QPolygonF()
        for i in range(4):
            ang = math.pi / 2 * i + rot - math.pi / 2
            poly.append(QPointF(cx + r * math.cos(ang), cy + r * math.sin(ang)))
        painter.drawPolygon(poly)


def _star_fill(painter: QPainter, cx: float, cy: float, r: float,
               color: QColor) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(color))
    painter.drawPath(_octagram(cx, cy, r))


# ── StarPattern: the living backdrop ─────────────────────────────────────────

class StarPattern(QWidget):
    """
    Full-area geometric backdrop:
      • vertical gradient between two tones of the theme background
      • a soft radial glow at top-centre (light through a dome)
      • an 8-point-star lattice at very low opacity, drifting slowly
      • a gentle corner vignette

    Call set_theme(dict) to recolor. The drift is a 20-second gentle
    oscillation — barely perceptible, makes the screen feel alive.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setSizePolicy(
            self.sizePolicy().horizontalPolicy(),
            self.sizePolicy().verticalPolicy()
        )

        self._bg = QColor("#0d2626")
        self._bg_hi = QColor("#143838")
        self._glow = QColor("#a8e6d0")
        self._line = QColor("#20a080")
        self._line_alpha = 20
        self._light_bg = False

        self._phase = 0.0
        self._t0 = time.perf_counter()
        self._drift_timer = QTimer(self)
        self._drift_timer.setInterval(120)
        self._drift_timer.timeout.connect(self._drift_tick)
        self._drift_timer.start()

    def stop(self) -> None:
        """Stop the background drift animation timer."""
        self._drift_timer.stop()

    # ── Theming ─────────────────────────────────────────────────────────────

    def set_theme(self, theme: dict) -> None:
        bg = QColor(theme.get("bg_solid", "#0d2626"))
        accent = QColor(theme.get("accent", "#20a080"))
        arabic = QColor(theme.get("text_arabic", "#a8e6d0"))
        self._bg = bg
        self._light_bg = bg.lightness() > 160
        self._bg_hi = _mix(bg, QColor(255, 255, 255), 0.05) if not self._light_bg \
            else _mix(bg, QColor(0, 0, 0), 0.04)
        self._glow = arabic
        self._line = accent
        self._line_alpha = 22 if self._light_bg else 18
        self.update()

    # ── Drift ───────────────────────────────────────────────────────────────

    def _drift_tick(self) -> None:
        # One full slow sine loop every ~40 s of screen-space drift
        t = time.perf_counter() - self._t0
        self._phase = (math.sin(t / 12.0) * 24.0 + 24.0)
        self.update()

    # ── Paint ───────────────────────────────────────────────────────────────

    def paintEvent(self, _ev) -> None:
        w, h = self.width(), self.height()
        if w <= 1 or h <= 1:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 1. Vertical gradient base
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, self._bg_hi)
        grad.setColorAt(0.55, self._bg)
        grad.setColorAt(1.0, _mix(self._bg, QColor(0, 0, 0), 0.18))
        p.fillRect(self.rect(), grad)

        # 2. Dome glow — light pooling at the top centre
        glow = QRadialGradient(QPointF(w / 2, h * 0.18),
                              math.sqrt(w * w + h * h) * 0.72)
        gc = QColor(self._glow)
        gc.setAlpha(34 if not self._light_bg else 52)
        glow.setColorAt(0.0, gc)
        gc_end = QColor(self._glow)
        gc_end.setAlpha(0)
        glow.setColorAt(1.0, gc_end)
        p.fillRect(self.rect(), glow)

        # 3. Star lattice, clipped, drifting
        p.save()
        p.setClipRect(self.rect())
        off = self._phase
        cell = 110.0
        col0 = int(-off / cell) - 1
        row0 = int(-off / cell) - 1
        for r in range(row0, int(h / cell) + 3):
            for c in range(col0, int(w / cell) + 3):
                cx = c * cell + off
                cy = r * cell + off
                if (r + c) % 2:
                    cx += cell / 2
                    cy += cell / 2
                _star_squares(p, cx, cy, cell * 0.30,
                               _c(self._line.name(), self._line_alpha), 1.0)
                _star_fill(p, cx, cy, cell * 0.11,
                           _c(self._line.name(), self._line_alpha + 8))
        p.restore()

        # 4. Vignette — darken the corners for focus
        vig = QRadialGradient(QPointF(w / 2, h / 2), math.hypot(w, h) * 0.60)
        vig.setColorAt(0.0, QColor(0, 0, 0, 0))
        vig.setColorAt(1.0, QColor(0, 0, 0, 46 if not self._light_bg else 20))
        p.fillRect(self.rect(), vig)

        p.end()


# ── CountdownRing ─────────────────────────────────────────────────────────────

class CountdownRing(QWidget):
    """
    Animated break-timer ring.
      • arc drains smoothly over `total_seconds` (4 fps tick + interpolation)
      • faint "heartbeat" scale pulse while counting
      • on completion: turns accent, reads "Alhamdulillah", emits `complete`
    """

    complete = pyqtSignal()

    def __init__(self, size: int = 120, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._total = 0.0
        self._remaining = 0.0
        self._draw_frac = 1.0
        self._pulse = 1.0
        self._done = False
        self._t0 = 0.0

        self._accent = QColor("#20a080")
        self._track = QColor(255, 255, 255, 26)
        self._text = QColor("#f0f0f0")
        self._light_bg = False
        self._glow = QColor("#20a080")
        self._glow.setAlpha(64)

        self._tick = QTimer(self)
        self._tick.setInterval(250)
        self._tick.timeout.connect(self._on_tick)

    # ── Theming ─────────────────────────────────────────────────────────────

    def set_theme(self, theme: dict) -> None:
        self._accent = QColor(theme.get("accent", "#20a080"))
        self._text = QColor(theme.get("text_primary", "#f0f0f0"))
        self._light_bg = QColor(theme.get("bg_solid", "#000")).lightness() > 160
        self._track = QColor(0, 0, 0, 32) if self._light_bg else QColor(255, 255, 255, 26)
        self._glow = QColor(self._accent)
        self._glow.setAlpha(58)
        self.update()

    # ── Control ─────────────────────────────────────────────────────────────

    def stop(self) -> None:
        """Stop the countdown timer cleanly."""
        self._tick.stop()

    def start_countdown(self, total_seconds: int) -> None:
        self._total = max(1.0, float(total_seconds))
        self._remaining = self._total
        self._draw_frac = 1.0
        self._done = False
        self._pulse = 1.0
        self._t0 = time.perf_counter()
        self._tick.start()
        self._on_tick()

    def _on_tick(self) -> None:
        elapsed = time.perf_counter() - self._t0
        self._remaining = max(0.0, self._total - elapsed)
        self._draw_frac = self._remaining / self._total if self._total else 0.0
        if self._remaining <= 0:
            if not self._done:
                self._done = True
                self._pulse = 1.0
                self._tick.stop()
                self.update()
                self.complete.emit()
        else:
            # faint heartbeat: 1.000 → 1.014 over 1.6 s
            self._pulse = 1.0 + 0.014 * (0.5 + 0.5 *
                                          math.sin(elapsed * 2 * math.pi / 1.6))
            self.update()

    # ── Paint ───────────────────────────────────────────────────────────────

    def paintEvent(self, _ev) -> None:
        s = self._size
        m = s // 2
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(m, m)
        p.scale(self._pulse, self._pulse)

        pen_w = 5.0 if s >= 100 else 4.0
        r_out = (s - 4) / 2.0

        # Track (full circle ring + faint medallion fill)
        arc_r = (s - pen_w - 6) / 2.0
        fill_c = QColor(self._track)
        fill_c.setAlpha(max(10, self._track.alpha() // 2))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill_c)
        p.drawEllipse(QPointF(0, 0), arc_r, arc_r)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(self._track, pen_w))
        p.drawEllipse(QPointF(0, 0), arc_r, arc_r)

        # Glow under the active arc + the arc itself
        if self._draw_frac > 0.001:
            glow_pen = QPen(self._glow, pen_w + 7, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap)
            p.setPen(glow_pen)
            self._draw_arc(p, self._draw_frac, pen_w + 7, s)
            p.setPen(Qt.PenStyle.NoPen)

            arc_pen = QPen(self._accent, pen_w, Qt.PenStyle.SolidLine,
                           Qt.PenCapStyle.RoundCap)
            p.setPen(arc_pen)
            self._draw_arc(p, self._draw_frac, pen_w, s)
            p.setPen(Qt.PenStyle.NoPen)

        # Centre label
        if self._done:
            inner_w = 2.0 * arc_r - pen_w - 10.0
            f = QFont(latin_family(), 11, QFont.Weight.Bold)
            while f.pointSizeF() > 7.5 and QFontMetrics(f).horizontalAdvance("Alhamdulillah") > inner_w:
                f.setPointSizeF(f.pointSizeF() - 0.5)
            p.setFont(f)
            done_color = self._accent if self._light_bg else _mix(self._accent, QColor(255, 255, 255), 0.30)
            p.setPen(done_color)
            p.drawText(QRectF(-m, -m, s, s), Qt.AlignmentFlag.AlignCenter,
                       "Alhamdulillah")
        else:
            f = QFont(latin_family(), 21 if s >= 110 else 19, QFont.Weight.DemiBold)
            p.setFont(f)
            p.setPen(self._text)
            mm, ss = divmod(int(math.ceil(self._remaining)), 60)
            p.drawText(QRectF(-m, -m, s, s), Qt.AlignmentFlag.AlignCenter,
                       f"{mm:02d}:{ss:02d}")
        p.end()

    @staticmethod
    def _draw_arc(p: QPainter, frac: float, pen_w: float, size: int) -> None:
        """Draw the active arc, clockwise from 12 o'clock, spanning frac of the circle."""
        r = (size - pen_w - 6) / 2.0
        start = -90 * 16                    # 12 o'clock, 1/16-degree units
        span = int(360 * 16 * max(0.0, min(1.0, frac)))
        p.drawArc(QRectF(-r, -r, 2 * r, 2 * r), start, -span)  # negative = clockwise


# ── Drawn icons ───────────────────────────────────────────────────────────────

class Icons:
    """
    Vector icon painters — each paints centered on (x, y) within `size` px
    using the current painter. Geometric, on-brand, theme-safe (no emoji).
    """

    @staticmethod
    def crescent(p: QPainter, x: float, y: float, size: float, color: QColor) -> None:
        """Crescent moon — path with a punched-out hole (even-odd fill)."""
        r = size / 2
        path = QPainterPath()
        path.addEllipse(QPointF(x, y), r, r)
        hole = QPainterPath()
        hole.addEllipse(QPointF(x + r * 0.45, y - r * 0.22), r * 0.88, r * 0.88)
        path = path.subtracted(hole)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(color))
        p.drawPath(path)

    @staticmethod
    def star8(p: QPainter, x: float, y: float, size: float, color: QColor,
              filled: bool = True) -> None:
        if filled:
            _star_fill(p, x, y, size / 2, color)
        else:
            _star_squares(p, x, y, size / 2, color, 1.2)

    @staticmethod
    def diamond(p: QPainter, x: float, y: float, size: float, color: QColor) -> None:
        r = size / 2
        poly = QPolygonF([
            QPointF(x, y - r), QPointF(x + r, y),
            QPointF(x, y + r), QPointF(x - r, y),
        ])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(color))
        p.drawPolygon(poly)

    @staticmethod
    def ring(p: QPainter, x: float, y: float, size: float, color: QColor,
             width: float = 2.0) -> None:
        r = size / 2 - width / 2
        p.setPen(QPen(color, width))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x, y), r, r)

    @staticmethod
    def leaf(p: QPainter, x: float, y: float, size: float, color: QColor) -> None:
        r = size / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(color))
        path = QPainterPath(QPointF(x, y - r))
        path.cubicTo(x + r * 0.95, y - r * 0.55, x + r * 0.95, y + r * 0.55, x, y + r)
        path.cubicTo(x - r * 0.95, y + r * 0.55, x - r * 0.95, y - r * 0.55, x, y - r)
        p.drawPath(path)
        p.setPen(QPen(_mix(color, QColor(0, 0, 0), 0.4), 1.2))
        p.drawLine(QPointF(x, y - r * 0.75), QPointF(x, y + r * 0.75))

    @staticmethod
    def drop(p: QPainter, x: float, y: float, size: float, color: QColor) -> None:
        r = size / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(color))
        path = QPainterPath(QPointF(x, y - r))
        path.cubicTo(x + r * 0.85, y, x + r * 0.72, y + r * 0.75, x, y + r)
        path.cubicTo(x - r * 0.72, y + r * 0.75, x - r * 0.85, y, x, y - r)
        p.drawPath(path)
        # highlight
        p.setBrush(QBrush(QColor(255, 255, 255, 70)))
        p.drawEllipse(QPointF(x - r * 0.25, y + r * 0.15), r * 0.16, r * 0.22)

    @staticmethod
    def breath(p: QPainter, x: float, y: float, size: float, color: QColor) -> None:
        """Three concentric rings — the breathing/riq motif."""
        for f, a in ((1.0, 0.35), (0.64, 0.65), (0.32, 1.0)):
            c = QColor(color)
            c.setAlpha(int(255 * a))
            Icons.ring(p, x, y, size * f, c, 1.6)

    @staticmethod
    def pulse(p: QPainter, x: float, y: float, size: float, color: QColor) -> None:
        """Heartbeat line."""
        r = size / 2
        p.setPen(QPen(color, max(1.8, size * 0.07), Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        pts = [
            QPointF(x - r, y),
            QPointF(x - r * 0.45, y),
            QPointF(x - r * 0.20, y - r * 0.55),
            QPointF(x + r * 0.10, y + r * 0.55),
            QPointF(x + r * 0.30, y),
            QPointF(x + r, y),
        ]
        p.drawPolyline(QPolygonF(pts))

    @staticmethod
    def check(p: QPainter, x: float, y: float, size: float, color: QColor) -> None:
        p.setPen(QPen(color, max(2.0, size * 0.09), Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPointF(x - size * 0.30, y + size * 0.02),
                  QPointF(x - size * 0.08, y + size * 0.26))
        p.drawLine(QPointF(x - size * 0.08, y + size * 0.26),
                  QPointF(x + size * 0.34, y - size * 0.24))

    @staticmethod
    def keyboard(p: QPainter, x: float, y: float, size: float, color: QColor) -> None:
        """Keyboard — rounded rect with key dots."""
        r = size / 2
        p.setPen(QPen(color, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(x - r, y - r * 0.62, 2 * r, 1.24 * r), 3, 3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(color))
        for i in range(-2, 3):
            p.drawRoundedRect(
                QRectF(x + i * size * 0.16 - size * 0.05,
                       y - size * 0.28, size * 0.10, size * 0.10), 1.5, 1.5)
        # spacebar
        p.drawRoundedRect(QRectF(x - size * 0.30, y + size * 0.10,
                                 size * 0.60, size * 0.10), 1.5, 1.5)


# ── IconBadge: a themed circular medallion + drawn icon ─────────────────────

_ICON_MAP = {
    "star": Icons.star8,
    "crescent": Icons.crescent,
    "diamond": Icons.diamond,
    "leaf": Icons.leaf,
    "drop": Icons.drop,
    "breath": Icons.breath,
    "pulse": Icons.pulse,
    "check": Icons.check,
    "keyboard": Icons.keyboard,
    "ring": Icons.ring,
}


class IconBadge(QWidget):
    """
    A soft circular medallion with a drawn icon inside.
    Replaces emoji: consistent, on-brand, scales crisply.

    `kind` is one of Icons' static methods (see _ICON_MAP).
    set_theme(dict) recolors the badge.
    """

    KINDS = tuple(_ICON_MAP.keys())

    def __init__(self, kind: str = "star", size: int = 64,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._kind = kind if kind in _ICON_MAP else "star"
        self._size = size
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._badge_bg = QColor("#265c50")
        self._badge_bg.setAlpha(160)
        self._icon = QColor("#d9b44a")
        self._ring = QColor("#d9b44a")
        self._ring.setAlpha(140)
        self._drawn = _ICON_MAP.get(self._kind, Icons.star8)

    def set_kind(self, kind: str) -> None:
        if kind in _ICON_MAP:
            self._kind = kind
            self._drawn = _ICON_MAP[kind]
            self.update()

    def set_theme(self, theme: dict) -> None:
        self._badge_bg = QColor(theme.get("card_bg", "#1c5c50"))
        self._badge_bg.setAlpha(190)
        self._icon = QColor(theme.get("text_arabic", "#f3e3b3"))
        self._ring = QColor(theme.get("accent", "#d9b44a"))
        self._ring.setAlpha(150)
        self.update()

    def paintEvent(self, _ev) -> None:
        s = self._size
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = s / 2, s / 2
        r = s / 2 - 3

        # Soft filled disc
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self._badge_bg))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Accent ring
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(self._ring, 1.6))
        p.drawEllipse(QPointF(cx, cy), r - 1, r - 1)

        # The icon
        self._drawn(p, cx, cy, s * 0.46, self._icon)
        p.end()
