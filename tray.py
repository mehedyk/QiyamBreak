"""
QiyamBreak - System Tray
Lives in the system tray. Right-click menu for all controls.
The icon is a geometric 8-point star (khatam) — drawn, not a photo.
"""

import math
from pathlib import Path
from typing import Callable

from PyQt6.QtWidgets import QSystemTrayIcon, QMenu
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QBrush
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QFont

from motifs import Icons

_STATE_COLORS = {
    "running": "#d9b44a",   # gold
    "paused":  "#8a8f98",   # muted grey
}


def _load_app_icon() -> QIcon:
    """Try the bundled .ico/.png first; fall back to the drawn star icon."""
    assets_dir = Path(__file__).parent / "assets" / "icons"
    for name in ("qiyambreak.png", "qiyambreak.ico"):
        path = assets_dir / name
        if path.exists():
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    return _make_tray_icon("#d9b44a")


def _make_tray_icon(color: str = "#d9b44a") -> QIcon:
    """
    Drawn tray icon: an 8-point star in the accent color on a soft disc.
    64×64 source, downscales cleanly to 16/32/48.
    """
    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    cx, cy = size / 2, size / 2

    # Soft filled disc (very subtle)
    painter.setPen(Qt.PenStyle.NoPen)
    disc = QColor(color)
    disc.setAlpha(34)
    painter.setBrush(QBrush(disc))
    painter.drawEllipse(QPointF(cx, cy), cx - 2, cx - 2)

    # 8-point star outline
    Icons.star8(painter, cx, cy, size * 0.62, QColor(color), filled=False)

    # Center diamond fill
    Icons.diamond(painter, cx, cy, size * 0.24, QColor(color))

    # Small dots at the four cardinal points
    for ang in (0, 1, 2, 3):
        a = math.pi / 2 * ang
        r = size * 0.31
        px, py = cx + r * math.cos(a), cy + r * math.sin(a)
        painter.setBrush(QBrush(QColor(color)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(px, py), 2.4, 2.4)

    painter.end()
    return QIcon(pixmap)


class TrayIcon(QSystemTrayIcon):
    """
    System tray icon with right-click menu.
    Provides: status, pause/resume, test break, settings, about, quit.
    """

    def __init__(
        self,
        on_pause_resume: Callable[[bool], None],
        on_test_break: Callable[[], None],
        on_settings: Callable[[], None],
        on_about: Callable[[], None],
        on_quit: Callable[[], None],
        parent=None,
    ):
        super().__init__(parent)
        self._on_pause_resume = on_pause_resume
        self._on_test_break = on_test_break
        self._on_settings = on_settings
        self._on_about = on_about
        self._on_quit = on_quit
        self._paused = False

        self._icon_running = _load_app_icon()
        self._icon_paused = _make_tray_icon(_STATE_COLORS["paused"])
        self.setIcon(self._icon_running)
        self.setToolTip("QiyamBreak — tracking sitting time")

        self._build_menu()
        self.activated.connect(self._on_activated)

    def _build_menu(self):
        menu = QMenu()

        # Status (non-clickable header)
        self._status_action = menu.addAction("Running — 0:00 elapsed")
        self._status_action.setEnabled(False)
        menu.addSeparator()

        # Pause / Resume
        self._pause_action = menu.addAction("Pause")
        self._pause_action.triggered.connect(self._toggle_pause)
        menu.addSeparator()

        # Test break
        self._test_action = menu.addAction("Test break now")
        self._test_action.triggered.connect(self._on_test_break)

        # Settings
        settings_action = menu.addAction("Settings")
        settings_action.triggered.connect(self._on_settings)

        # About
        about_action = menu.addAction("About · Privacy · Terms")
        about_action.triggered.connect(self._on_about)
        menu.addSeparator()

        # Quit
        quit_action = menu.addAction("Quit QiyamBreak")
        quit_action.triggered.connect(self._on_quit)

        self.setContextMenu(menu)

    def _toggle_pause(self):
        self._paused = not self._paused
        if self._paused:
            self._pause_action.setText("Resume")
            self.setIcon(self._icon_paused)
            self.setToolTip("QiyamBreak — paused")
            self._status_action.setText("Paused")
        else:
            self._pause_action.setText("Pause")
            self.setIcon(self._icon_running)
            self.setToolTip("QiyamBreak — tracking sitting time")
            self._status_action.setText("Running — 0:00 elapsed")
        self._on_pause_resume(self._paused)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason):
        # Double-click / left-click → open settings
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._on_settings()

    def set_break_active(self, active: bool) -> None:
        """Disable pause/test actions while a break overlay is active."""
        self._pause_action.setEnabled(not active)
        self._test_action.setEnabled(not active)

    def update_status(self, elapsed_seconds: int, total_seconds: int, on_break: bool = False):
        """Update the tray tooltip and status menu item with elapsed time."""
        elapsed_min = elapsed_seconds // 60
        elapsed_sec = elapsed_seconds % 60
        if on_break:
            self._status_action.setText("On break — stand up and stretch")
            self.setToolTip("QiyamBreak — break in progress")
            return
        if self._paused:
            self._status_action.setText(f"Paused — {elapsed_min:02d}:{elapsed_sec:02d} elapsed")
            self.setToolTip("QiyamBreak — paused")
            return

        remaining = max(0, total_seconds - elapsed_seconds)
        remaining_min = remaining // 60
        remaining_sec = remaining % 60

        self._status_action.setText(
            f"Running — {elapsed_min:02d}:{elapsed_sec:02d} elapsed · "
            f"{remaining_min:02d}:{remaining_sec:02d} until break"
        )
        self.setToolTip(f"QiyamBreak — break in {remaining_min}m {remaining_sec}s")

    def show_break_notification(self):
        """Show a system notification when a break starts."""
        self.showMessage(
            "QiyamBreak — time to move",
            "You've been sitting a while. Stand, walk, and stretch.",
            QSystemTrayIcon.MessageIcon.Information,
            3000,
        )
