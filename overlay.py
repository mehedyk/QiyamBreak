"""
QiyamBreak — Break Overlay
The break moment. A calm, premium, geometrically-ornamented fullscreen view:
a living star-pattern backdrop, a calligraphic dua hero, a task + a game,
and a countdown ring that turns gold when you may stand.

Design principles
  • Zero image assets — everything is QPainter vector work (survives PyInstaller).
  • No emoji in the UI — drawn icons + clean type.
  • Multi-monitor: the primary overlay drives mirror windows on the rest.
  • The dismiss button stays locked for `break_seconds`, then unlocks.
"""

from __future__ import annotations

import random
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal, QEasingCurve, QPropertyAnimation
from PyQt6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QFrame, QSizePolicy, QGraphicsOpacityEffect,
)
from PyQt6.QtGui import QScreen, QGuiApplication, QFont, QPainter, QColor, QPen

from content_loader import content
from theme_manager import theme_manager
from motifs import StarPattern, CountdownRing, IconBadge, Icons
from fonts import arabic_family
from games import (TypingGame, ReflexGame, MathGame, BreathingGame,
                   PostureCheck, DhikrGame)


def _arabic_font(size: int, weight) -> QFont:
    f = QFont(arabic_family(), size, weight)
    f.setStyleStrategy(QFont.StyleStrategy.PreferMatch)
    return f


def _colored(color: str, alpha: int = 255) -> QColor:
    q = QColor(color)
    if not q.isValid():
        q = QColor("#888888")
    q.setAlpha(alpha)
    return q


# ── Decorative divider: line · star · line ─────────────────────────────────

class Divider(QWidget):
    """A thin ruled line with a small eight-point star at the centre."""

    def __init__(self, theme: dict, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(24)
        self._line = _colored(theme.get("card_border", "#333"), 220)
        self._star = _colored(theme.get("accent", "#d9b44a"), 235)

    def paintEvent(self, _ev) -> None:
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cy = h / 2
        cx = w / 2
        gap = 30
        p.setPen(QPen(self._line, 1.0))
        p.drawLine(0, int(cy), int(cx - gap), int(cy))
        p.drawLine(int(cx + gap), int(cy), int(w), int(cy))
        Icons.star8(p, cx, cy, 18, self._star, filled=False)
        Icons.diamond(p, cx, cy, 9, self._star)
        p.end()


# ── The main overlay ───────────────────────────────────────────────────────

class BreakOverlay(QWidget):
    """Full break overlay. Emits `dismissed(stats)` when closed after the min break."""

    dismissed = pyqtSignal(dict)

    def __init__(self, config: dict, parent: Optional[QWidget] = None) -> None:
        super().__init__(None)
        self._config = config
        self._break_seconds: int = max(30, int(config.get("break_seconds", 120)))
        self._game_result: dict = {}
        self._dismissed_flag: bool = False
        self._game_widget = None
        self._mirrors: list[QWidget] = []
        self._fading_widgets: list[QWidget] = []

        theme_id = config.get("theme", "mosque_noor")
        if config.get("random_theme", False) or theme_id == "random":
            self._theme = theme_manager.get_random_theme()
        else:
            self._theme = theme_manager.get_theme(theme_id)

        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        screen = QGuiApplication.primaryScreen()
        self._compact = bool(screen and screen.geometry().height() < 900)
        self._setup_window()
        self._build_ui()
        self._fade_in()
        self._ring.start_countdown(self._break_seconds)
        self._ring.complete.connect(self._on_ring_complete,
                                    Qt.ConnectionType.UniqueConnection)

        if screen:
            self.setGeometry(screen.geometry())

    # ── Window ─────────────────────────────────────────────────────────────

    def _setup_window(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setWindowState(Qt.WindowState.WindowFullScreen)
        self.setObjectName("OverlayWindow")
        self.setStyleSheet(theme_manager.build_overlay_qss(self._theme))

    # ── UI ─────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        main = QVBoxLayout(self)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        stage = QWidget()
        stage.setObjectName("Stage")
        grid = QGridLayout(stage)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)

        self._bg = StarPattern(stage)
        self._bg.set_theme(self._theme)
        grid.addWidget(self._bg, 0, 0)

        content_root = QWidget()
        content_root.setObjectName("ContentRoot")
        col_layout = QVBoxLayout(content_root)
        col_layout.setContentsMargins(0, 0, 0, 0)
        col_layout.setSpacing(0)
        col_layout.addStretch(1 if self._compact else 2)
        col_layout.addWidget(self._build_column(), 0,
                             alignment=Qt.AlignmentFlag.AlignHCenter)
        col_layout.addStretch(1 if self._compact else 3)
        grid.addWidget(content_root, 0, 0)   # on top of the pattern

        self._content_root = content_root
        main.addWidget(stage, 1)

    def _build_column(self) -> QFrame:
        col = QFrame()
        col.setObjectName("ContentColumn")
        col.setMaximumWidth(1240)
        v = QVBoxLayout(col)
        if self._compact:
            v.setContentsMargins(36, 12, 36, 12)
            v.setSpacing(10)
        else:
            v.setContentsMargins(48, 24, 48, 24)
            v.setSpacing(20)

        # ── Header: crescent + wordmark … countdown ring ─────────────────
        header = QHBoxLayout()
        header.setSpacing(12)
        badge = IconBadge("crescent", 36 if self._compact else 42, col)
        badge.set_theme(self._theme)
        self._fading_widgets.append(badge)
        header.addWidget(badge)

        word = QLabel("QiyamBreak")
        word.setObjectName("Wordmark")
        self._fading_widgets.append(word)
        header.addWidget(word)
        sub = QLabel("—  قِيام بريك")
        sub.setObjectName("WordmarkArabic")
        sub.setFont(_arabic_font(15, QFont.Weight.Normal))
        self._fading_widgets.append(sub)
        header.addWidget(sub)
        header.addStretch(1)

        self._ring = CountdownRing(94 if self._compact else 116, col)
        self._ring.set_theme(self._theme)
        self._fading_widgets.append(self._ring)
        header.addWidget(self._ring)
        v.addLayout(header)

        div = Divider(self._theme)
        if self._compact:
            div.setFixedHeight(16)
        v.addWidget(div)

        # ── Dua hero ───────────────────────────────────────────────────────
        if self._config.get("show_duas", True):
            dua = self._build_dua_card()
            self._fading_widgets.append(dua)
            v.addWidget(dua)

        # ── Task + Game row ────────────────────────────────────────────────
        show_t, show_g = self._config.get("show_tasks", True), self._config.get("show_games", True)
        if show_t or show_g:
            row = QHBoxLayout()
            row.setSpacing(16 if self._compact else 22)
            if show_t:
                task = self._build_task_card()
                self._fading_widgets.append(task)
                row.addWidget(task, 5)
            if show_g:
                game = self._build_game_card()
                if game:
                    self._fading_widgets.append(game)
                    row.addWidget(game, 7)
            v.addLayout(row, 1)

        # ── Reminder ───────────────────────────────────────────────────────
        reminder = content.get_reminder()
        if reminder:
            rem_wrap = QFrame()
            rem_wrap.setObjectName("ReminderCard")
            rl = QVBoxLayout(rem_wrap)
            if self._compact:
                rl.setContentsMargins(14, 8, 14, 8)
                rl.setSpacing(2)
            else:
                rl.setContentsMargins(18, 12, 18, 12)
                rl.setSpacing(4)
            rem = QLabel(f"“{reminder['text']}”")
            rem.setObjectName("ReminderText")
            rem.setWordWrap(True)
            rem.setAlignment(Qt.AlignmentFlag.AlignCenter)
            src = QLabel(reminder.get("source", ""))
            src.setObjectName("ReminderSource")
            src.setAlignment(Qt.AlignmentFlag.AlignCenter)
            rl.addWidget(rem)
            rl.addWidget(src)
            self._fading_widgets.append(rem_wrap)
            v.addWidget(rem_wrap)

        # ── Dismiss ────────────────────────────────────────────────────────
        self._dismiss_btn = QPushButton("Stand up first")
        self._dismiss_btn.setObjectName("DismissButton")
        self._dismiss_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._dismiss_btn.setEnabled(False)
        self._dismiss_btn.clicked.connect(self._dismiss)
        self._fading_widgets.append(self._dismiss_btn)
        v.addWidget(self._dismiss_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        return col

    # ── Dua hero card ─────────────────────────────────────────────────────

    def _build_dua_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("DuaCard")
        layout = QVBoxLayout(card)
        if self._compact:
            layout.setContentsMargins(24, 12, 24, 12)
            layout.setSpacing(4)
        else:
            layout.setContentsMargins(30, 22, 30, 20)
            layout.setSpacing(8)

        dua = content.get_dua() or {
            "arabic": "سُبْحَانَ اللهِ وَبِحَمْدِهِ",
            "transliteration": "Subhanallahi wa bihamdihi",
            "meaning": "Glory be to Allah and His is the praise.",
            "source": "Bukhari & Muslim",
        }

        ar = QLabel(dua["arabic"])
        ar.setObjectName("DuaArabic")
        ar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ar.setWordWrap(True)
        ar.setFont(_arabic_font(25 if self._compact else 36, QFont.Weight.DemiBold))
        layout.addWidget(ar)

        tl = QLabel(dua.get("transliteration", ""))
        tl.setObjectName("DuaTranslit")
        tl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tl.setWordWrap(True)
        layout.addWidget(tl)

        ml = QLabel(f"“{dua.get('meaning', '')}”")
        ml.setObjectName("DuaMeaning")
        ml.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ml.setWordWrap(True)
        layout.addWidget(ml)

        sl = QLabel(f"— {dua.get('source', '')}")
        sl.setObjectName("DuaSource")
        sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(sl)

        return card

    # ── Task card ──────────────────────────────────────────────────────────

    _TASK_ICON = {
        "physical": "pulse", "stretch": "leaf", "hydration": "drop",
        "eye": "breath", "breathing": "breath", "reflection": "crescent",
    }

    def _build_task_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("TaskCard")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(card)
        if self._compact:
            layout.setContentsMargins(18, 14, 18, 14)
            layout.setSpacing(8)
        else:
            layout.setContentsMargins(24, 20, 24, 20)
            layout.setSpacing(10)

        task = content.get_task() or {
            "title": "Walk Around",
            "instruction": "Stand up and walk for a minute. Let your body move.",
            "type": "physical",
        }
        icon = IconBadge(self._TASK_ICON.get(task.get("type", "physical"), "star"),
                         44 if self._compact else 52, card)
        icon.set_theme(self._theme)
        top = QHBoxLayout()
        top.addStretch(1)
        top.addWidget(icon)
        top.addStretch(1)
        layout.addStretch(1)
        layout.addLayout(top)

        title = QLabel(task.get("title", "Move"))
        title.setObjectName("CardTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        instr = QLabel(task.get("instruction", ""))
        instr.setObjectName("CardBody")
        instr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        instr.setWordWrap(True)
        instr.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.MinimumExpanding)
        layout.addWidget(instr)
        layout.addStretch(1)

        return card

    # ── Game card ──────────────────────────────────────────────────────────

    def _build_game_card(self) -> Optional[QFrame]:
        rotation: list = self._config.get("game_rotation", [])
        active = [g for g in rotation
                  if g in ("typing", "reflex", "math", "breathing", "posture", "dhikr")]
        if not active:
            return None
        game_type = random.choice(active)

        theme = self._theme
        if game_type == "typing":
            gw = TypingGame(mode=self._config.get("typing_mode", "accuracy"), theme=theme)
        elif game_type == "reflex":
            gw = ReflexGame(theme=theme)
        elif game_type == "math":
            gw = MathGame(theme=theme)
        elif game_type == "breathing":
            gw = BreathingGame(theme=theme)
        elif game_type == "posture":
            gw = PostureCheck(theme=theme)
        elif game_type == "dhikr":
            gw = DhikrGame(theme=theme)
        else:
            return None

        gw.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        gw.finished.connect(self._on_game_finished)
        self._game_widget = gw
        return gw

    # ── Fade in ────────────────────────────────────────────────────────────

    def _fade_in(self) -> None:
        """Staggered opacity fade of the whole content column."""
        self._opacity = QGraphicsOpacityEffect(self._content_root)
        self._opacity.setOpacity(0.0)
        self._content_root.setGraphicsEffect(self._opacity)
        self._anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._anim.setDuration(600)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        # Clear effect when fade finishes so child effects don't collide
        self._anim.finished.connect(lambda: self._content_root.setGraphicsEffect(None))
        self._anim.start()

    # ── Ring completion / dismiss ──────────────────────────────────────────

    def _on_ring_complete(self) -> None:
        if self._dismissed_flag:
            return
        self._dismiss_btn.setEnabled(True)
        self._dismiss_btn.setText("Alhamdulillah — I’m up")
        self._dismiss_btn.setObjectName("DismissButtonReady")
        self._dismiss_btn.style().unpolish(self._dismiss_btn)
        self._dismiss_btn.style().polish(self._dismiss_btn)
        self._dismiss_btn.update()

        # gentle pulse on the now-enabled button
        eff = QGraphicsOpacityEffect(self._dismiss_btn)
        self._dismiss_btn.setGraphicsEffect(eff)
        self._btn_anim = QPropertyAnimation(eff, b"opacity", self)
        self._btn_anim.setDuration(850)
        self._btn_anim.setStartValue(0.5)
        self._btn_anim.setEndValue(1.0)
        self._btn_anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._btn_anim.finished.connect(lambda: self._dismiss_btn.setGraphicsEffect(None))
        self._btn_anim.start()

        for m in self._mirrors:
            m._on_complete()

    def _on_game_finished(self, result: dict) -> None:
        self._game_result = result

    def _stop_timers(self) -> None:
        self._bg.stop()
        self._ring.stop()
        if self._game_widget is not None:
            self._game_widget.stop()

    def _dismiss(self) -> None:
        if not self._dismiss_btn.isEnabled() or self._dismissed_flag:
            return
        self._dismissed_flag = True
        self._stop_timers()
        stats = {
            "break_duration": self._break_seconds,
            "game_result": self._game_result,
        }
        for m in self._mirrors:
            m.force_close()
        self.dismissed.emit(stats)
        self.close()

    def add_mirror(self, w: QWidget) -> None:
        self._mirrors.append(w)

    # ── Events ─────────────────────────────────────────────────────────────

    def keyPressEvent(self, event) -> None:
        if not self._dismiss_btn.isEnabled():
            event.ignore()
            return
        if event.key() == Qt.Key.Key_Escape:
            self._dismiss()
        else:
            event.ignore()

    def closeEvent(self, event) -> None:
        if not self._dismissed_flag:
            event.ignore()
        else:
            self._stop_timers()
            event.accept()


# ── Mirror overlay for secondary monitors ──────────────────────────────────

class MirrorOverlay(QWidget):
    """A calm companion window on a second monitor: pattern + dua + ring."""

    def __init__(self, theme: dict, total_seconds: int, screen: QScreen,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(None)
        self._theme = theme
        self._total = total_seconds
        self._allow_close = False
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setWindowState(Qt.WindowState.WindowFullScreen)
        self.setObjectName("MirrorWindow")
        self.setStyleSheet(theme_manager.build_mirror_qss(theme))
        self.setGeometry(screen.geometry())
        self._build(theme)

    def _build(self, theme: dict) -> None:
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)

        self._bg = StarPattern(self)
        self._bg.set_theme(theme)
        grid.addWidget(self._bg, 0, 0)

        root = QWidget()
        root.setObjectName("ContentRoot")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(60, 40, 60, 40)
        outer.setSpacing(18)
        outer.addStretch(2)

        title = QLabel("It’s time to move")
        title.setObjectName("MirrorTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(title)

        dua = content.get_dua_mirror() or {
            "arabic": "اللَّهُمَّ أَعِنِّي عَلَى ذِكْرِكَ وَشُكْرِكَ وَحُسْنِ عِبَادَتِكَ",
        }
        ar = QLabel(dua.get("arabic", ""))
        ar.setObjectName("MirrorArabic")
        ar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ar.setWordWrap(True)
        ar.setFont(_arabic_font(26, QFont.Weight.Normal))
        outer.addWidget(ar)

        self._ring = CountdownRing(108, root)
        self._ring.set_theme(theme)
        outer.addWidget(self._ring, alignment=Qt.AlignmentFlag.AlignCenter)
        self._ring.start_countdown(self._total)

        self._done_label = QLabel("Alhamdulillah — you may stand up")
        self._done_label.setObjectName("MirrorTitle")
        self._done_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._done_label.hide()
        outer.addWidget(self._done_label)

        outer.addStretch(3)
        grid.addWidget(root, 0, 0)

    def _on_complete(self) -> None:
        """Called by the primary overlay when the min break is up."""
        self._done_label.show()

    def force_close(self) -> None:
        """Close the mirror cleanly when the primary break overlay dismisses."""
        self._allow_close = True
        self._bg.stop()
        self._ring.stop()
        self.close()

    def closeEvent(self, event) -> None:
        if not self._allow_close:
            event.ignore()
        else:
            self._bg.stop()
            self._ring.stop()
            event.accept()


# ── helpers ─────────────────────────────────────────────────────────────────
