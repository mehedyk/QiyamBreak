"""
QiyamBreak - Theme Manager
Loads themes from themes.json and generates the QSS for every surface.
All fonts are resolved from the bundled set (see fonts.py) so the app
looks identical on any machine.
"""

import json
import random
from pathlib import Path
from typing import Optional

from fonts import (latin_family, arabic_family, arabic_family_fallback,
                   monospace_family)

_THEMES_PATH = Path(__file__).parent / "themes" / "themes.json"

_FALLBACK_THEME = {
    "id": "mosque_noor",
    "name": "Mosque Noor",
    "bg_solid": "#06231f",
    "text_primary": "#eef6f0",
    "text_secondary": "#9ec4b4",
    "text_arabic": "#f3e3b3",
    "accent": "#d9b44a",
    "card_bg": "#0c312c",
    "card_border": "#245548",
    "button_bg": "#d9b44a",
    "button_text": "#06231f",
    "button_hover": "#e8c968",
}


class ThemeManager:
    def __init__(self) -> None:
        self._themes: dict[str, dict] = {}
        self._loaded = False

    def load(self) -> None:
        try:
            with open(_THEMES_PATH, "r", encoding="utf-8") as f:
                data = json.loads(f.read(65536))
            if isinstance(data, list):
                for t in data:
                    if isinstance(t, dict) and "id" in t:
                        self._themes[t["id"]] = t
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass
        self._loaded = True

    # ── Accessors ─────────────────────────────────────────────────────────

    def get_theme(self, theme_id: str) -> dict:
        if not self._loaded:
            self.load()
        return self._themes.get(theme_id, _FALLBACK_THEME)

    def get_random_theme(self) -> dict:
        if not self._loaded:
            self.load()
        if not self._themes:
            return _FALLBACK_THEME
        return random.choice(list(self._themes.values()))

    def get_theme_names(self) -> list[tuple[str, str]]:
        """(id, name) tuples for the settings dropdown / swatches."""
        if not self._loaded:
            self.load()
        return [(t["id"], t.get("name", t["id"])) for t in self._themes.values()]

    def all_themes(self) -> list[dict]:
        if not self._loaded:
            self.load()
        return list(self._themes.values())

    # ── QSS builders ──────────────────────────────────────────────────────

    def build_overlay_qss(self, theme: dict) -> str:
        """Stylesheet for the fullscreen break overlay (v2 premium layout)."""
        bg        = theme.get("bg_solid", "#06231f")
        text_p    = theme.get("text_primary", "#eef6f0")
        text_s    = theme.get("text_secondary", "#9ec4b4")
        text_ar   = theme.get("text_arabic", "#f3e3b3")
        accent    = theme.get("accent", "#d9b44a")
        card_bg   = theme.get("card_bg", "#0c312c")
        card_bdr  = theme.get("card_border", "#245548")
        btn_bg    = theme.get("button_bg", accent)
        btn_txt   = theme.get("button_text", "#06231f")
        btn_hov   = theme.get("button_hover", accent)

        ui = f"'{latin_family()}', 'DejaVu Sans', 'Segoe UI', 'Ubuntu', sans-serif"
        ar = f"'{arabic_family()}', '{arabic_family_fallback()}', serif"
        mono = f"'{monospace_family()}', 'Consolas', monospace"

        # Reminder border: darken on light themes so it stays visible
        light_bg = self._is_light(bg)
        rem_bdr = self._dip(card_bdr, 28) if light_bg else self._lift(card_bdr, 40)
        # Card depth: subtle top-light gradient gives a soft "lit from above" feel
        card_grad = (
            f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {self._lift(card_bg)}, stop:0.55 {card_bg}, stop:1 {self._dip(card_bg)});"
        )
        # Same for buttons
        btn_grad = (
            f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {self._lift(btn_bg)}, stop:1 {btn_bg});"
        )

        return f"""
        QWidget#OverlayWindow, QWidget#Stage, QWidget#ContentRoot {{
            background: transparent;
        }}
        QFrame#ContentColumn {{
            background: transparent;
        }}

        /* ── wordmark ─────────────────────────────────────────────────── */
        QLabel#Wordmark {{
            color: {text_p};
            font-family: {ui};
            font-size: 20px;
            font-weight: 800;
            letter-spacing: 2px;
            background: transparent;
        }}
        QLabel#WordmarkArabic {{
            color: {accent};
            font-family: {ar};
            background: transparent;
        }}

        /* ── dua hero ───────────────────────────────────────────────── */
        QFrame#DuaCard {{
            background: {card_grad};
            border: 1px solid {card_bdr};
            border-radius: 14px;
        }}
        QLabel#DuaArabic {{
            color: {text_ar};
            font-family: {ar};
            background: transparent;
            letter-spacing: 0;
            padding: 4px 0;
        }}
        QLabel#DuaTranslit {{
            color: {text_s};
            font-family: {ui};
            font-size: 14px;
            font-style: italic;
            background: transparent;
        }}
        QLabel#DuaMeaning {{
            color: {text_p};
            font-family: {ui};
            font-size: 14px;
            background: transparent;
        }}
        QLabel#DuaSource {{
            color: {accent};
            font-family: {ui};
            font-size: 12px;
            font-weight: 600;
            letter-spacing: 1px;
            background: transparent;
        }}

        /* ── task / game cards ──────────────────────────────────────── */
        QFrame#TaskCard, QFrame#GameCard {{
            background: {card_grad};
            border: 1px solid {card_bdr};
            border-radius: 14px;
        }}
        QLabel#CardTitle {{
            color: {text_p};
            font-family: {ui};
            font-size: 19px;
            font-weight: 700;
            background: transparent;
        }}
        QLabel#CardBody {{
            color: {text_s};
            font-family: {ui};
            font-size: 14px;
            background: transparent;
        }}

        /* ── reminder strip ─────────────────────────────────────────── */
        QFrame#ReminderCard {{
            background: transparent;
            border: 1px solid {rem_bdr};
            border-radius: 10px;
        }}
        QLabel#ReminderText {{
            color: {text_s};
            font-family: {ui};
            font-size: 13px;
            font-style: italic;
            background: transparent;
        }}
        QLabel#ReminderSource {{
            color: {accent};
            font-family: {ui};
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 1px;
            background: transparent;
        }}

        /* ── dismiss ────────────────────────────────────────────────── */
        QPushButton#DismissButton, QPushButton#DismissButtonReady {{
            background: {btn_grad};
            color: {btn_txt};
            border: none;
            border-radius: 22px;
            font-family: {ui};
            font-size: 16px;
            font-weight: 700;
            letter-spacing: 0.5px;
            padding: 12px 40px;
            min-width: 240px;
        }}
        QPushButton#DismissButton:hover {{
            background: {btn_hov};
        }}
        QPushButton#DismissButton:disabled {{
            background: {card_bdr};
            color: {text_s};
        }}
        QPushButton#DismissButtonReady {{
            /* accent glow behind the ready button */
            border: 1px solid {self._lift(accent, 60)};
        }}

        /* ── mirror window ──────────────────────────────────────────── */
        QLabel#MirrorTitle {{
            color: {text_p};
            font-family: {ui};
            font-size: 30px;
            font-weight: 300;
            letter-spacing: 1px;
            background: transparent;
        }}
        QLabel#MirrorArabic {{
            color: {text_ar};
            font-family: {ar};
            background: transparent;
        }}
        """

    def build_mirror_qss(self, theme: dict) -> str:
        return self.build_overlay_qss(theme)

    def build_settings_qss(self, theme: dict) -> str:
        """Stylesheet for settings + about windows."""
        bg       = theme.get("bg_solid", "#06231f")
        text_p   = theme.get("text_primary", "#eef6f0")
        text_s   = theme.get("text_secondary", "#9ec4b4")
        card_bg  = theme.get("card_bg", "#0c312c")
        card_bdr = theme.get("card_border", "#245548")
        btn_bg   = theme.get("button_bg", theme.get("accent", "#d9b44a"))
        btn_txt  = theme.get("button_text", "#06231f")
        btn_hov  = theme.get("button_hover", btn_bg)
        accent   = theme.get("accent", "#d9b44a")

        ui = f"'{latin_family()}', 'DejaVu Sans', 'Segoe UI', 'Ubuntu', sans-serif"
        card_grad = (
            f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {self._lift(card_bg)}, stop:1 {card_bg});"
        )

        return f"""
        QDialog, QWidget {{
            background-color: {bg};
            color: {text_p};
            font-family: {ui};
        }}
        QLabel {{
            color: {text_p};
            font-family: {ui};
        }}
        QTabWidget::pane {{
            border: 1px solid {card_bdr};
            border-radius: 10px;
            background: {bg};
        }}
        QTabBar::tab {{
            background: transparent;
            color: {text_s};
            font-family: {ui};
            font-size: 13px;
            font-weight: 600;
            padding: 8px 18px;
            margin-right: 4px;
            border-radius: 8px;
        }}
        QTabBar::tab:selected {{
            background: {accent};
            color: {btn_txt};
        }}
        QTabBar::tab:hover:!selected {{
            background: {card_bdr};
            color: {text_p};
        }}
        QGroupBox {{
            color: {text_s};
            border: 1px solid {card_bdr};
            background: {card_grad};
            border-radius: 10px;
            margin-top: 14px;
            padding: 12px 10px 10px 10px;
            font-size: 13px;
            font-weight: 600;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 12px;
            padding: 0 6px;
            color: {accent};
        }}
        QSlider::groove:horizontal {{
            background: {card_bdr};
            height: 5px;
            border-radius: 3px;
        }}
        QSlider::handle:horizontal {{
            background: {accent};
            width: 18px;
            height: 18px;
            margin: -7px 0;
            border-radius: 9px;
        }}
        QSlider::sub-page:horizontal {{
            background: {accent};
            border-radius: 3px;
        }}
        QComboBox {{
            background-color: {card_bg};
            color: {text_p};
            border: 1px solid {card_bdr};
            border-radius: 8px;
            padding: 6px 10px;
            font-family: {ui};
        }}
        QComboBox QAbstractItemView {{
            background-color: {card_bg};
            color: {text_p};
            selection-background-color: {accent};
            selection-color: {btn_txt};
            border: 1px solid {card_bdr};
            outline: 0;
        }}
        QComboBox::drop-down {{
            border: none;
        }}
        QCheckBox {{
            color: {text_p};
            spacing: 10px;
            font-family: {ui};
        }}
        QCheckBox::indicator {{
            width: 18px;
            height: 18px;
            border: 1.5px solid {card_bdr};
            border-radius: 5px;
            background: {card_bg};
        }}
        QCheckBox::indicator:checked {{
            background: {accent};
            border-color: {accent};
        }}
        QPushButton {{
            background-color: {btn_bg};
            color: {btn_txt};
            border: none;
            border-radius: 8px;
            font-family: {ui};
            font-size: 14px;
            font-weight: 600;
            padding: 9px 22px;
        }}
        QPushButton:hover {{
            background-color: {btn_hov};
        }}
        QPushButton:disabled {{
            background-color: {card_bdr};
            color: {text_s};
        }}
        QScrollArea, QScrollArea > QWidget > QWidget {{
            background: {bg};
        }}
        QScrollBar:vertical, QScrollBar:horizontal {{
            background: {card_bg};
            width: 9px;
            height: 9px;
            border-radius: 5px;
        }}
        QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
            background: {card_bdr};
            border-radius: 5px;
            min-height: 30px;
            min-width: 30px;
        }}
        QScrollBar::add-line, QScrollBar::sub-line {{
            height: 0;
            width: 0;
        }}
        """

    # ── small color utilities ───────────────────────────────────────────

    @staticmethod
    def _is_light(color: str) -> bool:
        from PyQt6.QtGui import QColor
        q = QColor(color)
        return q.isValid() and q.lightness() > 160

    @staticmethod
    def _lift(color: str, amt: int = 22) -> str:
        """Lighten a hex color (for gradient tops / hover states)."""
        from PyQt6.QtGui import QColor
        q = QColor(color)
        if not q.isValid():
            return color
        r = min(255, q.red() + amt)
        g = min(255, q.green() + amt)
        b = min(255, q.blue() + amt)
        return f"#{r:02x}{g:02x}{b:02x}"

    @staticmethod
    def _dip(color: str, amt: int = 14) -> str:
        """Darken a hex color (for gradient bottoms)."""
        from PyQt6.QtGui import QColor
        q = QColor(color)
        if not q.isValid():
            return color
        r = max(0, q.red() - amt)
        g = max(0, q.green() - amt)
        b = max(0, q.blue() - amt)
        return f"#{r:02x}{g:02x}{b:02x}"


# Module-level singleton
theme_manager = ThemeManager()
