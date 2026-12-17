"""
QiyamBreak - Mini Games
Six break games, each a self-contained QFrame emitting a `finished` signal.
All accept a `theme: dict` so they render in the active palette — no
hardcoded colors, no emoji.

  1. TypingGame     WPM + accuracy, personal-best tracking
  2. ReflexGame     watch & repeat a sequence
  3. MathGame       quick arithmetic
  4. BreathingGame  box-breathing pacer
  5. PostureCheck   interactive checklist
  6. DhikrGame      a tasbih-style dhikr counter (SubhanAllah / Hamd / Akbar)
"""

from __future__ import annotations

import random
import time
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QRectF, QPointF
from PyQt6.QtWidgets import (
    QFrame, QLabel, QLineEdit, QPushButton, QVBoxLayout, QHBoxLayout,
    QWidget, QSizePolicy,
)
from PyQt6.QtGui import QFont, QPainter, QColor, QPen, QBrush

from content_loader import content
from fonts import arabic_family, latin_family, monospace_family


def _colored(c: str, a: int = 255) -> QColor:
    q = QColor(c)
    if not q.isValid():
        q = QColor("#888888")
    q.setAlpha(a)
    return q


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
        a.alpha(),
    )


def _arabic_font(size: int = 20, weight=QFont.Weight.Normal) -> QFont:
    f = QFont(arabic_family(), size, weight)
    f.setStyleStrategy(QFont.StyleStrategy.PreferMatch)
    return f


class BaseGame(QFrame):
    """All games inherit from this. Emits `finished(result_dict)` when done."""

    finished = pyqtSignal(dict)

    def __init__(self, theme: Optional[dict] = None, parent=None):
        super().__init__(parent)
        self._theme = theme or {}
        self.setObjectName("GameCard")
        self._start_time: Optional[float] = None
        # Convenience colors pulled from the theme
        self._text_p = _colored(self._theme.get("text_primary", "#f0f0f0"))
        self._text_s = _colored(self._theme.get("text_secondary", "#888888"))
        self._accent = _colored(self._theme.get("accent", "#d9b44a"))
        self._arabic = _colored(self._theme.get("text_arabic", "#f3e3b3"))

    def _elapsed_ms(self) -> int:
        if self._start_time is None:
            return 0
        return int((time.perf_counter() - self._start_time) * 1000)

    def stop(self) -> None:
        """Stop any internal timers cleanly when the overlay closes."""
        pass

    def _title(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {self._text_p.name()}; "
                         f"font-size: 18px; font-weight: bold;")
        return lbl

    def _subtitle(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {self._text_s.name()}; font-size: 13px;")
        return lbl


# ── 1. Typing ────────────────────────────────────────────────────────────────

class TypingGame(BaseGame):
    """Type a displayed passage. Tracks WPM + accuracy. Accuracy or timed mode."""

    def __init__(self, mode: str = "accuracy", theme: Optional[dict] = None,
                 parent=None):
        super().__init__(theme, parent)
        self._mode = mode if mode in ("accuracy", "timed") else "accuracy"
        self._text_data = content.get_typing_text() or {
            "text": "Subhanallahi wa bihamdihi",
            "note": "Glory be to Allah and His is the praise.",
        }
        self._target = self._text_data["text"]
        self._started = False
        self._timer: Optional[QTimer] = None
        self._time_left = 30
        self._finished_flag = False
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        layout.addWidget(self._title("Typing Challenge"))
        layout.addWidget(self._subtitle(
            "Accuracy — no rush" if self._mode == "accuracy"
            else "Timed — 30 seconds"))

        mono = f"'{monospace_family()}', 'Consolas', 'Courier New', monospace"
        self._prompt_label = QLabel(self._target)
        self._prompt_label.setWordWrap(True)
        self._prompt_label.setTextFormat(Qt.TextFormat.RichText)
        self._prompt_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._prompt_label.setMinimumHeight(62)
        self._prompt_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self._prompt_label.setStyleSheet(
            f"font-family: {mono};"
            f"font-size: 14px; color: {self._text_p.name()};")
        layout.addWidget(self._prompt_label)

        self._input = QLineEdit()
        self._input.setMinimumHeight(36)
        self._input.setPlaceholderText("Start typing here…")
        self._input.setStyleSheet(
            f"background-color: {self._theme.get('card_bg', '#0c312c')};"
            f"color: {self._text_p.name()};"
            f"border: 1.5px solid {self._theme.get('card_border', '#245548')};"
            f"border-radius: 8px; font-size: 14px; padding: 6px 10px;"
            f"font-family: {mono};")
        self._input.textChanged.connect(self._on_text_changed)
        layout.addWidget(self._input)

        note = QLabel(self._text_data.get("note", ""))
        note.setStyleSheet(f"color: {self._accent.name()}; font-size: 12px;")
        note.setWordWrap(True)
        note.setMinimumHeight(32)
        note.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout.addWidget(note)

        self._stats = QLabel("")
        self._stats.setStyleSheet(
            f"font-size: 14px; font-weight: bold; color: {self._accent.name()};")
        self._stats.hide()
        layout.addWidget(self._stats)

        if self._mode == "timed":
            self._countdown = QLabel("30s left")
            self._countdown.setStyleSheet(f"color: {self._accent.name()}; font-size: 15px;")
            layout.addWidget(self._countdown)

        layout.addStretch(1)
        self._input.setFocus()

    def _on_text_changed(self, typed: str):
        if self._finished_flag:
            return
        if not self._started and typed:
            self._started = True
            self._start_time = time.perf_counter()
            if self._mode == "timed":
                self._timer = QTimer(self)
                self._timer.timeout.connect(self._tick_timer)
                self._timer.start(1000)
        if typed == self._target:
            self._finish(typed)
        self._color_prompt(typed)

    def _color_prompt(self, typed: str):
        light_card = _colored(self._theme.get("card_bg", "#0c312c")).lightness() > 160
        ok, bad = ("#1b7a46", "#b83232") if light_card else ("#6fd0a0", "#e07a7a")
        base = self._text_p.name()
        result = ""
        for i, ch in enumerate(self._target):
            esc = self._esc(ch)
            if i < len(typed):
                result += f'<span style="color:{ok if typed[i] == ch else bad}">{esc}</span>'
            else:
                result += f'<span style="color:{base}">{esc}</span>'
        self._prompt_label.setText(result)

    @staticmethod
    def _esc(ch: str) -> str:
        return {"&": "&amp;", "<": "&lt;", ">": "&gt;"}.get(ch, ch)

    def _tick_timer(self):
        self._time_left -= 1
        self._countdown.setText(f"{self._time_left}s left")
        if self._time_left <= 0:
            if self._timer:
                self._timer.stop()
            self._finish(self._input.text())

    @staticmethod
    def _calc_wpm(typed: str, elapsed_sec: float) -> int:
        if elapsed_sec < 0.5:
            return 0
        return int((len(typed.split()) / elapsed_sec) * 60)

    def _calc_accuracy(self, typed: str) -> int:
        if not self._target:
            return 100
        correct = sum(1 for a, b in zip(typed, self._target) if a == b)
        total = max(len(self._target), len(typed))
        return int((correct / total) * 100) if total else 100

    def _finish(self, typed: str):
        if self._finished_flag:
            return
        self._finished_flag = True
        if self._timer:
            self._timer.stop()
        self._input.setReadOnly(True)
        elapsed = max(self._elapsed_ms() / 1000.0, 0.5)
        wpm = self._calc_wpm(typed, elapsed)
        acc = self._calc_accuracy(typed)
        self._stats.setText(f"{wpm} WPM  ·  {acc}% accuracy — {self._comment(wpm, acc)}")
        self._stats.show()
        self.finished.emit({"game": "typing", "wpm": wpm, "accuracy": acc,
                            "elapsed_seconds": round(elapsed, 1)})

    def stop(self) -> None:
        if self._timer:
            self._timer.stop()

    @staticmethod
    def _comment(wpm: int, acc: int) -> str:
        if acc < 70:
            return "accuracy over speed — 'make things easy'"
        if wpm < 25:
            return "good start; consistency is what matters"
        if wpm < 45:
            return "solid, average typist range"
        if wpm < 70:
            return "above average — mashallah"
        return "subhanallah, that's fast"


# ── 2. Reflex ────────────────────────────────────────────────────────────────

class ReflexGame(BaseGame):
    """Watch a sequence of glowing pads, then repeat it."""

    def __init__(self, theme: Optional[dict] = None, parent=None):
        super().__init__(theme, parent)
        self._sequence: list[int] = []
        self._user_seq: list[int] = []
        self._score = 0
        self._awaiting = False
        self._ended = False
        self._seq_timer = QTimer(self)
        self._seq_timer.setSingleShot(True)
        self._build_ui()
        self._schedule(500, self._next_round)

    def _schedule(self, ms: int, fn) -> None:
        self._seq_timer.stop()
        try:
            self._seq_timer.timeout.disconnect()
        except TypeError:
            pass
        self._seq_timer.timeout.connect(fn)
        self._seq_timer.start(ms)

    def stop(self) -> None:
        self._seq_timer.stop()
        for pad in self._pads:
            pad.stop()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        layout.addWidget(self._title("Reflex Tap"))
        self._instruction = self._subtitle("Watch the sequence, then repeat it")
        layout.addWidget(self._instruction)

        row = QHBoxLayout()
        row.setSpacing(14)
        self._pads: list[_Pad] = []
        colors = [
            self._theme.get("accent", "#d9b44a"),
            self._theme.get("text_arabic", "#f3e3b3"),
            "#3a90d8", "#3ab858", "#9b6dff",
        ]
        for i in range(5):
            pad = _Pad(colors[i % len(colors)], self._theme, index=i)
            pad.pressed.connect(self._user_tap)
            pad.setEnabled(False)
            self._pads.append(pad)
            row.addWidget(pad)
        row.addStretch(1)
        layout.addLayout(row)

        self._score_label = self._title("Score: 0")
        self._score_label.setStyleSheet(
            f"color: {self._accent.name()}; font-size: 15px; font-weight: bold;")
        layout.addWidget(self._score_label)

    def _next_round(self):
        self._sequence.append(random.randint(0, 4))
        self._user_seq = []
        self._awaiting = False
        self._instruction.setText(f"Watch… (length {len(self._sequence)})")
        for pad in self._pads:
            pad.setEnabled(False)
        self._play_sequence(0)

    def _play_sequence(self, idx: int):
        if self._ended:
            return
        if idx >= len(self._sequence):
            self._instruction.setText("Your turn — repeat it")
            self._awaiting = True
            for pad in self._pads:
                pad.setEnabled(True)
            return
        self._pads[self._sequence[idx]].flash()
        self._schedule(440, lambda i=idx + 1: self._play_sequence(i))

    def _user_tap(self, idx: int):
        if not self._awaiting or self._ended:
            return
        self._user_seq.append(idx)
        pos = len(self._user_seq) - 1
        if self._user_seq[pos] != self._sequence[pos]:
            self._instruction.setText(f"Missed it — final score {self._score}")
            self._end()
            return
        if len(self._user_seq) == len(self._sequence):
            self._score += 1
            self._score_label.setText(f"Score: {self._score}")
            if self._score >= 5:
                self._instruction.setText(f"MashAllah! {self._score} in a row")
                self._end()
            else:
                self._awaiting = False
                self._schedule(600, self._next_round)

    def _end(self):
        if self._ended:
            return
        self._ended = True
        self._awaiting = False
        self._seq_timer.stop()
        for pad in self._pads:
            pad.setEnabled(False)
        self.finished.emit({"game": "reflex", "score": self._score})


class _Pad(QWidget):
    """A tappable rounded pad that can flash to light up briefly."""
    pressed = pyqtSignal(int)

    def __init__(self, color: str, theme: dict, parent=None, index: int = 0):
        super().__init__(parent)
        self._index = index
        self._base = _colored(color)
        self._dim = _mix(_colored(theme.get("card_bg", "#0c312c")), self._base, 0.5)
        self._lit = self._base
        self._state = self._dim
        self._enabled = False
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._unflash)
        self.setFixedSize(58, 58)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def flash(self) -> None:
        self._state = self._lit
        self.update()
        self._flash_timer.start(340)

    def stop(self) -> None:
        self._flash_timer.stop()

    def _unflash(self) -> None:
        if self._state == self._lit:
            self._state = self._dim
            self.update()

    def setEnabled(self, on: bool) -> None:  # noqa: A003 — mirrors QWidget
        self._enabled = on
        super().setEnabled(on)

    def mousePressEvent(self, e):
        if self._enabled and e.button() == Qt.MouseButton.LeftButton:
            self.pressed.emit(self._index)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self._state))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 12, 12)
        p.setPen(QPen(_colored("#ffffff", 34), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(2, 2, self.width() - 4, self.height() - 4), 11, 11)
        p.end()


# ── 3. Mental Math ───────────────────────────────────────────────────────────

class MathGame(BaseGame):
    def __init__(self, theme: Optional[dict] = None, parent=None):
        super().__init__(theme, parent)
        self._questions = self._gen(5)
        self._current = 0
        self._score = 0
        self._advancing = False
        self._start_time = time.perf_counter()
        self._advance_timer = QTimer(self)
        self._advance_timer.setSingleShot(True)
        self._advance_timer.timeout.connect(self._show_question)
        self._build_ui()
        self._show_question()

    def stop(self) -> None:
        self._advance_timer.stop()

    def _gen(self, n: int):
        qs = []
        for _ in range(n):
            a, b = random.randint(2, 20), random.randint(2, 20)
            op = random.choice(["+", "-", "×"])
            if op == "+":
                qs.append((f"{a} + {b}", a + b))
            elif op == "-":
                big, small = max(a, b), min(a, b)
                qs.append((f"{big} − {small}", big - small))
            else:
                a, b = random.randint(2, 12), random.randint(2, 12)
                qs.append((f"{a} × {b}", a * b))
        return qs

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        layout.addWidget(self._title("Mental Math"))
        self._progress = self._subtitle("Question 1 of 5")
        layout.addWidget(self._progress)

        self._q = QLabel("")
        self._q.setStyleSheet(f"color: {self._text_p.name()}; "
                               f"font-size: 30px; font-weight: bold;")
        self._q.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._q)

        self._answer = QLineEdit()
        self._answer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._answer.setPlaceholderText("Your answer…")
        self._answer.setStyleSheet(
            f"background-color: {self._theme.get('card_bg', '#0c312c')};"
            f"color: {self._text_p.name()};"
            f"border: 1.5px solid {self._theme.get('card_border', '#245548')};"
            f"border-radius: 8px; font-size: 20px; padding: 10px;")
        self._answer.returnPressed.connect(self._check)
        layout.addWidget(self._answer)

        self._feedback = QLabel("")
        self._feedback.setStyleSheet(f"color: {self._accent.name()}; font-size: 14px;")
        layout.addWidget(self._feedback)

    def _show_question(self):
        self._advancing = False
        if self._current >= len(self._questions):
            self._end()
            return
        q, _ = self._questions[self._current]
        self._progress.setText(f"Question {self._current + 1} of {len(self._questions)}")
        self._q.setText(q)
        self._answer.setReadOnly(False)
        self._answer.clear()
        self._answer.setFocus()

    def _check(self):
        if self._advancing or self._current >= len(self._questions):
            return
        try:
            ans = int(self._answer.text().strip())
        except ValueError:
            self._feedback.setText("Numbers only, please")
            return
        self._advancing = True
        self._answer.setReadOnly(True)
        _, correct = self._questions[self._current]
        if ans == correct:
            self._score += 1
            self._feedback.setText("✓  Correct")
        else:
            self._feedback.setText(f"✗  It was {correct}")
        self._current += 1
        self._advance_timer.start(650)

    def _end(self):
        elapsed = round(time.perf_counter() - self._start_time, 1)
        self._q.setText(f"{self._score}/5  ·  {elapsed}s")
        self._answer.hide()
        self._feedback.setText("Your brain is still working — alhamdulillah")
        self.finished.emit({"game": "math", "score": self._score, "elapsed": elapsed})


# ── 4. Breathing ─────────────────────────────────────────────────────────────

class BreathingGame(BaseGame):
    """Box-breathing pacer with an animated scaling disc (4 in, 4 hold, 4 out, 4 hold)."""

    def __init__(self, cycles: int = 4, theme: Optional[dict] = None, parent=None):
        super().__init__(theme, parent)
        self._cycles_total = cycles
        self._cycle = 0
        self._phase = 0
        self._count = 0
        self._build_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)
        layout.addWidget(self._title("Box Breathing"), alignment=Qt.AlignmentFlag.AlignCenter)

        self._disc = _BreathDisc(self._theme)
        layout.addWidget(self._disc, alignment=Qt.AlignmentFlag.AlignCenter)

        self._phase_label = QLabel("Get ready…")
        self._phase_label.setStyleSheet(f"color: {self._text_p.name()}; "
                                        f"font-size: 18px; font-weight: bold;")
        self._phase_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._phase_label)

        self._count_label = QLabel("4")
        self._count_label.setStyleSheet(f"color: {self._accent.name()}; "
                                        f"font-size: 32px; font-weight: bold;")
        self._count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._count_label)

        self._cycle_label = self._subtitle(f"Cycle 1 of {self._cycles_total}")
        layout.addWidget(self._cycle_label, alignment=Qt.AlignmentFlag.AlignCenter)

    def _phase_size(self, phase: int, dur: int, count: int) -> float:
        """0..1 target scale. Inhale grows, exhale shrinks, holds stay."""
        frac = count / max(1, dur - 1)
        if phase == 0:   # breathe in → grow
            return 0.35 + 0.65 * frac
        if phase == 2:   # breathe out → shrink
            return 1.0 - 0.65 * frac
        return 1.0 if phase == 1 else 0.35  # holds

    def _tick(self):
        name, dur = "Breathe In", 4
        if self._phase == 0:
            name = "Breathe In"
        elif self._phase == 1:
            name = "Hold"
        elif self._phase == 2:
            name = "Breathe Out"
        else:
            name = "Hold"
        dur = 4

        self._phase_label.setText(name)
        self._count_label.setText(str(dur - self._count))
        self._disc.set_target(self._phase_size(self._phase, dur, self._count))
        self._count += 1
        if self._count >= dur:
            self._count = 0
            self._phase = (self._phase + 1) % 4
            if self._phase == 0:
                self._cycle += 1
                if self._cycle >= self._cycles_total:
                    self._timer.stop()
                    self._cycle_label.setText(f"Complete — {self._cycles_total} cycles")
                    self._phase_label.setText("Alhamdulillah ✓")
                    self._count_label.setText("✦")
                    self.finished.emit({"game": "breathing", "cycles": self._cycle})
                else:
                    self._cycle_label.setText(f"Cycle {self._cycle + 1} of {self._cycles_total}")

    def stop(self) -> None:
        self._timer.stop()
        self._disc.stop()


class _BreathDisc(QWidget):
    """A disc that eases toward its target size (grow on inhale, shrink on exhale)."""

    def __init__(self, theme: dict, parent=None):
        super().__init__(parent)
        self._size = 116
        self.setFixedSize(self._size, self._size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._accent = _colored(theme.get("accent", "#d9b44a"))
        self._inner = _mix(self._accent, QColor(255, 255, 255), 0.35)
        self._current = 0.35
        self._target = 0.35
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(40)
        self._anim_timer.timeout.connect(self._step_anim)

    def stop(self) -> None:
        self._anim_timer.stop()

    def set_target(self, frac: float) -> None:
        self._target = max(0.2, min(1.0, frac))
        if not self._anim_timer.isActive():
            self._anim_timer.start()
        self.update()

    def _step_anim(self) -> None:
        self._current += (self._target - self._current) * 0.18
        if abs(self._target - self._current) <= 0.004:
            self._current = self._target
            self._anim_timer.stop()
        self.update()

    def paintEvent(self, _ev) -> None:
        s = self._size
        cx = s / 2
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = s / 2 - 10
        rr = r * self._current + 6
        p.setPen(QPen(_colored(self._accent.name(), 90), 2.0))
        p.setBrush(QBrush(_colored(self._inner.name(), 55)))
        p.drawEllipse(QPointF(cx, cx), rr, rr)
        p.setPen(QPen(self._accent, 3.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cx), rr, rr)
        p.end()


# ── 5. Posture ───────────────────────────────────────────────────────────────

class PostureCheck(BaseGame):
    """Tick off posture fixes; when all six are done the game completes."""

    CHECKS = [
        "Feet flat on the floor",
        "Back against the chair, lower back supported",
        "Screen top at eye level",
        "Elbows near 90°",
        "Wrists straight, not bent",
        "Shoulders relaxed, ears over shoulders",
    ]

    def __init__(self, theme: Optional[dict] = None, parent=None):
        super().__init__(theme, parent)
        self._checked = [False] * len(self.CHECKS)
        self._done = False
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(5)
        layout.addWidget(self._title("Posture Check"))
        layout.addWidget(self._subtitle("Fix each item, then tick it off"))

        self._buttons: list[QPushButton] = []
        for i, item in enumerate(self.CHECKS):
            b = QPushButton(f"  ☐  {item}")
            b.setFixedHeight(28)
            b.clicked.connect(lambda checked, idx=i: self._toggle(idx))
            self._buttons.append(b)
            layout.addWidget(b)

        self._score_label = self._subtitle(f"0 / {len(self.CHECKS)} fixed")
        layout.addWidget(self._score_label)
        for i, b in enumerate(self._buttons):
            b.setStyleSheet(self._qss(i))

    def _qss(self, i: int) -> str:
        bg = self._theme.get("card_bg", "#0c312c")
        bdr = self._theme.get("card_border", "#245548")
        accent = self._theme.get("accent", "#d9b44a")
        text = self._theme.get("text_primary", "#f0f0f0")
        active = self._checked[i]
        return (f"QPushButton {{ background: {bg}; color: {text}; "
                f"border: 1.5px solid {accent if active else bdr}; "
                f"border-radius: 7px; padding: 3px 10px; font-size: 12.5px; "
                f"text-align: left; }} "
                f"QPushButton:hover {{ background: {bdr}; }}")

    def _refresh(self):
        n = sum(self._checked)
        for i, b in enumerate(self._buttons):
            icon = "✓" if self._checked[i] else "☐"
            b.setText(f"  {icon}  {self.CHECKS[i]}")
            b.setStyleSheet(self._qss(i))
        msg = f"{n} / {len(self.CHECKS)} fixed"
        if n == len(self.CHECKS):
            msg += "   ·   perfect ✓ mashallah"
            if not self._done:
                self._done = True
                self.finished.emit({"game": "posture", "score": n})
        self._score_label.setText(msg) if hasattr(self, "_score_label") else None

    def _toggle(self, idx: int):
        self._checked[idx] = not self._checked[idx]
        self._refresh()


# ── 6. Dhikr Counter ─────────────────────────────────────────────────────────

class DhikrGame(BaseGame):
    """
    A tasbih-style counter. Tap the central disc to count through a dhikr
    (SubhanAllah ×33, Alhamdulillah ×33, Allahu Akbar ×34).
    """

    PHRASES = [
        ("سُبْحَانَ اللّٰه", "SubhanAllah", "Glory be to Allah", 33),
        ("الْحَمْدُ لِلّٰه", "Alhamdulillah", "All praise is for Allah", 33),
        ("اللّٰهُ أَكْبَر", "Allahu Akbar", "Allah is the Greatest", 34),
    ]

    def __init__(self, theme: Optional[dict] = None, parent=None):
        super().__init__(theme, parent)
        self._idx = 0
        self._count = 0
        self._target = self.PHRASES[0][3]
        self._completed_rounds = 0
        self._transitioning = False
        self._ended = False
        self._round_timer = QTimer(self)
        self._round_timer.setSingleShot(True)
        self._build_ui()

    def stop(self) -> None:
        self._round_timer.stop()
        self._disc.stop()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)
        layout.addWidget(self._title("Dhikr Counter"), alignment=Qt.AlignmentFlag.AlignCenter)

        self._phrase_ar = QLabel("")
        self._phrase_ar.setStyleSheet(f"color: {self._arabic.name()};")
        self._phrase_ar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._phrase_ar.setFont(_arabic_font(26, QFont.Weight.DemiBold))
        layout.addWidget(self._phrase_ar)

        self._disc = _DhikrDisc(self._theme)
        self._disc.tapped.connect(self._on_tap)
        layout.addWidget(self._disc, alignment=Qt.AlignmentFlag.AlignCenter)

        self._count_label = QLabel("")
        self._count_label.setStyleSheet(f"color: {self._text_p.name()}; "
                                        f"font-size: 16px; font-weight: bold;")
        self._count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._count_label)

        # phrase switcher
        switch = QHBoxLayout()
        switch.setSpacing(8)
        switch.addStretch(1)
        self._switch_btns: list[QPushButton] = []
        for i, (_ar, tl, _m, _n) in enumerate(self.PHRASES):
            b = QPushButton(tl)
            b.clicked.connect(lambda checked, idx=i: self._load_phrase(idx))
            self._switch_btns.append(b)
            switch.addWidget(b)
        switch.addStretch(1)
        layout.addLayout(switch)

        self._load_phrase(0)

    def _switch_qss(self, active: bool) -> str:
        accent = self._theme.get("accent", "#d9b44a")
        bg = self._theme.get("card_bg", "#0c312c")
        bdr = self._theme.get("card_border", "#245548")
        text = self._theme.get("text_primary", "#f0f0f0")
        btn_text = self._theme.get("button_text", "#06231f")
        return (f"QPushButton {{ background: {accent if active else bg}; "
                f"color: {btn_text if active else text}; "
                f"border: 1.5px solid {accent if active else bdr}; "
                f"border-radius: 8px; padding: 6px 14px; font-size: 13px; "
                f"font-weight: {700 if active else 400}; }}")

    def _load_phrase(self, i: int):
        self._round_timer.stop()
        self._transitioning = False
        self._idx = i
        self._count = 0
        ar, _tl, _m, target = self.PHRASES[i]
        self._target = target
        self._phrase_ar.setText(ar)
        self._count_label.setText(f"0 / {target}")
        self._disc.reset(target)
        for j, b in enumerate(self._switch_btns):
            b.setStyleSheet(self._switch_qss(j == i))

    def _on_tap(self):
        if self._transitioning or self._ended:
            return
        self._count += 1
        self._disc.set_count(self._count)
        if self._count >= self._target:
            self._transitioning = True
            self._completed_rounds += 1
            self._count_label.setText(f"{self._target} ✓  — completed")
            self._disc.complete_pulse()
            try:
                self._round_timer.timeout.disconnect()
            except TypeError:
                pass
            if self._completed_rounds >= 3:
                self._round_timer.timeout.connect(self._end)
            else:
                next_idx = (self._idx + 1) % 3
                self._round_timer.timeout.connect(lambda idx=next_idx: self._load_phrase(idx))
            self._round_timer.start(900)
        else:
            self._count_label.setText(f"{self._count} / {self._target}")

    def _end(self):
        if self._ended:
            return
        self._ended = True
        self._transitioning = False
        self.finished.emit({"game": "dhikr", "rounds": self._completed_rounds})


class _DhikrDisc(QWidget):
    """A tappable circular pad with an inner progress arc and the count."""
    tapped = pyqtSignal()

    def __init__(self, theme: dict, parent=None):
        super().__init__(parent)
        self._size = 132
        self.setFixedSize(self._size, self._size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._accent = _colored(theme.get("accent", "#d9b44a"))
        self._card = _colored(theme.get("card_bg", "#0c312c"))
        self._border = _colored(theme.get("card_border", "#245548"))
        self._target = 33
        self._count = 0
        self._scale = 1.0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setSingleShot(True)
        self._pulse_timer.timeout.connect(self._reset_scale)

    def stop(self) -> None:
        self._pulse_timer.stop()

    def _reset_scale(self) -> None:
        self._scale = 1.0
        self.update()

    def reset(self, target: int) -> None:
        self._pulse_timer.stop()
        self._target = target
        self._count = 0
        self._scale = 1.0
        self.update()

    def set_count(self, n: int) -> None:
        self._count = n
        self._scale = 0.955
        self._pulse_timer.start(120)
        self.update()

    def complete_pulse(self) -> None:
        self._scale = 1.1
        self._pulse_timer.start(220)
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.tapped.emit()

    def paintEvent(self, _ev) -> None:
        s = self._size
        cx = s / 2
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(cx, cx)
        p.scale(self._scale, self._scale)
        p.translate(-cx, -cx)
        r = s / 2 - 8
        p.setPen(QPen(self._border, 2.0))
        p.setBrush(QBrush(self._card))
        p.drawEllipse(QPointF(cx, cx), r, r)
        frac = (self._count / self._target) if self._target else 0.0
        if frac > 0:
            p.setPen(QPen(self._accent, 6.0, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(cx - r + 5, cx - r + 5, 2 * r - 10, 2 * r - 10),
                      -90 * 16, -int(360 * 16 * min(1.0, frac)))
        p.setPen(self._accent)
        p.setFont(QFont(latin_family(), 30, QFont.Weight.Bold))
        p.drawText(QRectF(0, 0, s, s), Qt.AlignmentFlag.AlignCenter, str(self._count))
        p.end()
