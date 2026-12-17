"""
QiyamBreak - Settings Window
Premium tabbed dialog for all user configuration. Saves via config.py (validated).
Theme picker uses a swatch grid so the user can *see* each palette at a glance.
"""

from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
    QLabel, QSlider, QComboBox, QCheckBox,
    QPushButton, QTabWidget, QWidget, QFrame,
    QSizePolicy, QScrollArea, QButtonGroup, QMessageBox,
)
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush, QFont, QFontMetrics
from PyQt6.QtCore import QRectF, QPointF

from config import load_config, save_config, get_config_path
from theme_manager import theme_manager
from motifs import Icons, StarPattern
from fonts import arabic_family, latin_family

APP_VERSION = "1.1.0"


# ── Theme swatch: a small painted card showing a theme's palette ─────────────

class ThemeSwatch(QFrame):
    """
    A compact theme card: a little star-pattern preview + name + accent bar.
    Clickable; emits `activated(theme_id)` when picked.
    """
    activated = pyqtSignal(str)

    def __init__(self, theme: dict, selected: bool = False, parent=None):
        super().__init__(parent)
        self._theme = theme
        self._selected = selected
        self.setMinimumHeight(86)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(140)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.activated.emit(self._theme["id"])

    def set_selected(self, on: bool):
        self._selected = on
        self.update()

    def paintEvent(self, _ev) -> None:
        t = self._theme
        bg = QColor(t.get("bg_solid", "#06231f"))
        card = QColor(t.get("card_bg", "#0c312c"))
        accent = QColor(t.get("accent", "#d9b44a"))
        text_p = QColor(t.get("text_primary", "#eef6f0"))
        ar = QColor(t.get("text_arabic", "#f3e3b3"))

        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Card bg with a soft top glow
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bg))
        p.drawRoundedRect(QRectF(0, 0, w, h), 12, 12)

        # A small star pattern hint
        star_hint = QColor(ar)
        star_hint.setAlpha(30)
        for cx, cy in [(24, 20), (54, 28), (88, 18), (122, 26)]:
            Icons.star8(p, cx, cy, 14, star_hint, filled=False)

        # Top-right accent bar
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(accent))
        p.drawRoundedRect(QRectF(10, 8, w - 20, 4), 2, 2)

        # Mini dua mock
        p.setPen(QPen(ar, 1.2))
        p.setFont(QFont(arabic_family(), 10))
        p.drawText(QRectF(10, 24, w - 20, 24),
                   Qt.AlignmentFlag.AlignCenter,
                   "سُبْحَانَ اللّٰه")

        # Selection ring
        if self._selected:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(accent, 2.5))
            p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 11, 11)

        # Name label area (bottom strip)
        name_font = QFont(latin_family(), 9, QFont.Weight.DemiBold)
        p.setPen(text_p)
        p.setFont(name_font)
        name_rect = QRectF(8, h - 24, w - 16, 18)
        elided = QFontMetrics(name_font).elidedText(
            t.get("name", t.get("id", "")),
            Qt.TextElideMode.ElideRight,
            int(name_rect.width()),
        )
        p.drawText(name_rect,
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   elided)
        p.end()


# ── Settings window ───────────────────────────────────────────────────────────

class SettingsWindow(QDialog):
    """Settings dialog. Emits config_saved(dict) when user saves."""
    config_saved = pyqtSignal(dict)

    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self._config = dict(config)
        self.setWindowTitle("QiyamBreak — Settings")
        self.setMinimumSize(700, 600)
        self.setModal(True)

        theme = theme_manager.get_theme(self._config.get("theme", "mosque_noor"))
        self._theme = theme
        self.setStyleSheet(theme_manager.build_settings_qss(theme))

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(16)

        # Title + accent underline
        title = QLabel("Settings")
        title.setStyleSheet(
            f"font-size: 22px; font-weight: 800; color: {self._theme.get('text_primary')}; "
            f"letter-spacing: 1px;")
        layout.addWidget(title)

        accent_line = QFrame()
        accent_line.setFixedHeight(3)
        accent_line.setStyleSheet(
            f"background: {self._theme.get('accent')}; border: none; border-radius: 2px;")
        layout.addWidget(accent_line)

        tabs = QTabWidget()
        tabs.addTab(self._build_timer_tab(), "Timer")
        tabs.addTab(self._build_appearance_tab(), "Appearance")
        tabs.addTab(self._build_content_tab(), "Content")
        tabs.addTab(self._build_games_tab(), "Games")
        tabs.addTab(self._build_about_tab(), "About")
        layout.addWidget(tabs, 1)

        # Bottom buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()

        about_btn = QPushButton("About · Privacy")
        about_btn.clicked.connect(self._open_about)
        btn_row.addWidget(about_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("Save Settings")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)

        layout.addLayout(btn_row)

    # ── Timer tab ──────────────────────────────────────────────────────────

    def _build_timer_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(16)

        sit_group = QGroupBox("Sitting Duration")
        sit_layout = QVBoxLayout(sit_group)
        sit_val = self._config.get("sit_minutes", 30)
        self._sit_value_label = QLabel(f"{sit_val} minutes")
        self._sit_value_label.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {self._theme.get('text_primary')};")
        sit_layout.addWidget(self._sit_value_label)

        self._sit_slider = QSlider(Qt.Orientation.Horizontal)
        self._sit_slider.setMinimum(5)
        self._sit_slider.setMaximum(120)
        self._sit_slider.setValue(sit_val)
        self._sit_slider.setTickInterval(5)
        self._sit_slider.valueChanged.connect(
            lambda v: self._sit_value_label.setText(f"{v} minutes"))
        sit_layout.addWidget(self._sit_slider)

        note = QLabel("Recommended: 25–45 minutes — 30 is the sweet spot.")
        note.setWordWrap(True)
        note.setStyleSheet(f"font-size: 12px; color: {self._theme.get('text_secondary')};")
        sit_layout.addWidget(note)
        layout.addWidget(sit_group)

        break_group = QGroupBox("Minimum Break Duration")
        break_layout = QVBoxLayout(break_group)
        break_val = self._config.get("break_seconds", 120)
        self._break_value_label = QLabel(f"{break_val}s  ({break_val // 60}m {break_val % 60}s)")
        self._break_value_label.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {self._theme.get('text_primary')};")
        break_layout.addWidget(self._break_value_label)

        self._break_slider = QSlider(Qt.Orientation.Horizontal)
        self._break_slider.setMinimum(30)
        self._break_slider.setMaximum(300)
        self._break_slider.setValue(break_val)
        self._break_slider.setTickInterval(30)
        self._break_slider.valueChanged.connect(self._update_break_label)
        break_layout.addWidget(self._break_slider)

        note2 = QLabel("Minimum 30s — non-negotiable. Your spine needs it.")
        note2.setStyleSheet(f"font-size: 12px; color: {self._theme.get('text_secondary')};")
        break_layout.addWidget(note2)
        layout.addWidget(break_group)

        sys_group = QGroupBox("System")
        sys_layout = QVBoxLayout(sys_group)
        self._startup_check = QCheckBox("Launch QiyamBreak when I turn on my computer")
        self._startup_check.setChecked(self._config.get("start_on_boot", False))
        sys_layout.addWidget(self._startup_check)

        self._sound_check = QCheckBox("Play a chime when the break starts")
        self._sound_check.setChecked(self._config.get("sound_enabled", True))
        sys_layout.addWidget(self._sound_check)
        layout.addWidget(sys_group)

        layout.addStretch()
        return widget

    def _update_break_label(self, v: int):
        self._break_value_label.setText(f"{v}s  ({v // 60}m {v % 60}s)")

    # ── Appearance tab ─────────────────────────────────────────────────────

    def _build_appearance_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(14)

        self._random_theme_check = QCheckBox("Random theme on every break (keeps it fresh)")
        self._random_theme_check.setChecked(self._config.get("random_theme", False))
        layout.addWidget(self._random_theme_check)

        layout.addWidget(QLabel("Or pick a fixed theme:"))

        # Swatch grid inside a scroll area so all 14 themes fit cleanly
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        grid_container = QWidget()
        grid = QGridLayout(grid_container)
        grid.setContentsMargins(2, 2, 6, 2)
        grid.setSpacing(10)
        themes = theme_manager.all_themes()
        self._swatches: dict[str, ThemeSwatch] = {}
        current = self._config.get("theme", "mosque_noor")
        if current == "random" or not any(t["id"] == current for t in themes):
            current = themes[0]["id"] if themes else "mosque_noor"
        cols = 4
        for i, t in enumerate(themes):
            sw = ThemeSwatch(t, selected=(t["id"] == current))
            sw.activated.connect(self._select_theme)
            self._swatches[t["id"]] = sw
            grid.addWidget(sw, i // cols, i % cols)
        scroll.setWidget(grid_container)
        layout.addWidget(scroll, 1)

        # Theme description
        self._theme_desc = QLabel("")
        self._theme_desc.setWordWrap(True)
        self._theme_desc.setStyleSheet(
            f"font-size: 12px; font-style: italic; color: {self._theme.get('text_secondary')};")
        self._update_theme_desc(current)
        layout.addWidget(self._theme_desc)
        return widget

    def _select_theme(self, theme_id: str):
        for tid, sw in self._swatches.items():
            sw.set_selected(tid == theme_id)
        self._update_theme_desc(theme_id)

    def _update_theme_desc(self, theme_id: str):
        theme = theme_manager.get_theme(theme_id)
        self._theme_desc.setText(theme.get("description", ""))

    # ── Content tab ────────────────────────────────────────────────────────

    def _build_content_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(16)

        content_group = QGroupBox("What to Show During Breaks")
        content_layout = QVBoxLayout(content_group)

        self._show_duas_check = QCheckBox("Dua corner (Arabic · transliteration · meaning · source)")
        self._show_duas_check.setChecked(self._config.get("show_duas", True))
        content_layout.addWidget(self._show_duas_check)

        self._show_tasks_check = QCheckBox("Activity tasks (walk, stretch, water, …)")
        self._show_tasks_check.setChecked(self._config.get("show_tasks", True))
        content_layout.addWidget(self._show_tasks_check)

        self._show_games_check = QCheckBox("Mini games")
        self._show_games_check.setChecked(self._config.get("show_games", True))
        content_layout.addWidget(self._show_games_check)
        layout.addWidget(content_group)

        typing_group = QGroupBox("Typing Game Mode")
        typing_layout = QVBoxLayout(typing_group)
        self._typing_accuracy = QCheckBox("Accuracy mode — no time pressure (recommended)")
        self._typing_timed = QCheckBox("Timed mode — 30-second sprint")
        self._typing_group = QButtonGroup(self)
        self._typing_group.setExclusive(True)
        self._typing_group.addButton(self._typing_accuracy)
        self._typing_group.addButton(self._typing_timed)
        mode = self._config.get("typing_mode", "accuracy")
        self._typing_accuracy.setChecked(mode == "accuracy")
        self._typing_timed.setChecked(mode == "timed")
        typing_layout.addWidget(self._typing_accuracy)
        typing_layout.addWidget(self._typing_timed)
        layout.addWidget(typing_group)

        layout.addStretch()
        return widget

    # ── Games tab ──────────────────────────────────────────────────────────

    def _build_games_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(16)

        layout.addWidget(QLabel("Select which games appear in the break rotation:"))

        all_games = [
            ("typing",    "Typing Challenge — WPM + accuracy"),
            ("reflex",    "Reflex Tap — sequence memory"),
            ("math",      "Mental Math — quick arithmetic"),
            ("breathing", "Breathing Pacer — box breathing"),
            ("posture",   "Posture Check — fix your setup"),
            ("dhikr",     "Dhikr Counter — tasbih-style dhikr"),
        ]
        current_rotation = self._config.get("game_rotation", [g[0] for g in all_games])

        self._game_checks: dict[str, QCheckBox] = {}
        for gid, gname in all_games:
            cb = QCheckBox(gname)
            cb.setChecked(gid in current_rotation)
            self._game_checks[gid] = cb
            layout.addWidget(cb)

        note = QLabel("At least one game should be selected for the rotation to work.")
        note.setWordWrap(True)
        note.setStyleSheet(f"font-size: 12px; color: {self._theme.get('text_secondary')};")
        layout.addWidget(note)

        layout.addStretch()
        return widget

    # ── About tab ──────────────────────────────────────────────────────────

    def _build_about_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(14)

        # Wordmark
        wm = QLabel("QiyamBreak  —  قِيام بريك")
        wm.setStyleSheet(
            f"font-size: 20px; font-weight: 800; color: {self._theme.get('text_primary')}; "
            f"letter-spacing: 1px;")
        layout.addWidget(wm)

        info = [
            ("Version", APP_VERSION),
            ("Author", "S.M. Mehedy Kawser"),
            ("GitHub", "github.com/mehedyk"),
            ("License", "QSAL v1.0"),
            ("Config file", str(get_config_path())),
        ]
        for key, val in info:
            row = QHBoxLayout()
            k = QLabel(f"{key}:")
            k.setStyleSheet(f"font-weight: 700; color: {self._theme.get('text_secondary')}; min-width: 110px;")
            k.setFixedWidth(110)
            v = QLabel(val)
            v.setWordWrap(True)
            v.setStyleSheet(f"color: {self._theme.get('text_primary')};")
            row.addWidget(k)
            row.addWidget(v, 1)
            layout.addLayout(row)

        ayah = QLabel(
            "“And We have not sent you, [O Muhammad], except as a mercy to the worlds.”\n"
            "— Al-Anbiya 21:107\n\n"
            "Built with the intention of benefiting the Muslim community and all desk workers."
        )
        ayah.setWordWrap(True)
        ayah.setStyleSheet(
            f"font-style: italic; color: {self._theme.get('text_secondary')}; margin-top: 16px;")
        layout.addWidget(ayah)

        layout.addStretch()
        return widget

    # ── Save ───────────────────────────────────────────────────────────────

    def _open_about(self):
        from about import AboutWindow
        win = AboutWindow(self._config, version=APP_VERSION, parent=self)
        win.exec()

    def _save(self):
        game_rotation = [gid for gid, cb in self._game_checks.items() if cb.isChecked()]
        if not game_rotation:
            game_rotation = ["typing"]

        new_config = dict(self._config)
        new_config.update({
            "sit_minutes":    self._sit_slider.value(),
            "break_seconds":  self._break_slider.value(),
            "random_theme":   self._random_theme_check.isChecked(),
            "show_duas":      self._show_duas_check.isChecked(),
            "show_tasks":     self._show_tasks_check.isChecked(),
            "show_games":     self._show_games_check.isChecked(),
            "typing_mode":    "accuracy" if self._typing_accuracy.isChecked() else "timed",
            "sound_enabled":  self._sound_check.isChecked(),
            "start_on_boot":  self._startup_check.isChecked(),
            "game_rotation":  game_rotation,
        })

        # Persist theme choice
        selected = [tid for tid, sw in self._swatches.items() if sw._selected]
        if selected:
            new_config["theme"] = selected[0]

        if save_config(new_config):
            # Apply autostart
            import boot
            boot.set_start_on_boot(new_config.get("start_on_boot", False))
            self._config = new_config
            self.config_saved.emit(new_config)
            self.accept()
        else:
            self._save_error = True
            self._show_save_error()

    def _show_save_error(self):
        self._theme_desc.setText("⚠  Could not save — check disk permissions.")
        QMessageBox.warning(
            self,
            "Could not save settings",
            f"Unable to write configuration to:\n{get_config_path()}\n\nPlease check disk permissions.",
        )
