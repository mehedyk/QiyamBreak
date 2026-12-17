"""
Comprehensive test suite for QiyamBreak v1.1.0.
Runs headlessly using QT_QPA_PLATFORM=offscreen and an isolated temp config directory.
"""

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP_BASE = tempfile.mkdtemp(prefix="qiyambreak_tests_")
if sys.platform == "win32":
    os.environ["APPDATA"] = _TMP_BASE
else:
    os.environ["XDG_CONFIG_HOME"] = _TMP_BASE

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt6.QtWidgets import QApplication  # noqa: E402
from PyQt6.QtCore import Qt  # noqa: E402

_APP = QApplication.instance() or QApplication([])

import config  # noqa: E402
from content_loader import content  # noqa: E402
from theme_manager import theme_manager  # noqa: E402
from fonts import register_bundled_fonts, arabic_family, latin_family  # noqa: E402
from timer import SittingTimer  # noqa: E402
from sound import _synth_chime, _chime_file, play_chime  # noqa: E402
from overlay import BreakOverlay, MirrorOverlay  # noqa: E402
from settings import SettingsWindow  # noqa: E402
from about import AboutWindow, _md_to_html  # noqa: E402
from tray import TrayIcon  # noqa: E402
from games import (  # noqa: E402
    TypingGame, ReflexGame, MathGame, BreathingGame, PostureCheck, DhikrGame,
)


class TestConfig(unittest.TestCase):
    def setUp(self):
        cfg_path = config.get_config_path()
        if cfg_path.exists():
            cfg_path.unlink()

    def test_defaults_and_roundtrip(self):
        cfg = config.load_config()
        self.assertEqual(cfg["theme"], "mosque_noor")
        self.assertEqual(cfg["sit_minutes"], 30)
        self.assertEqual(cfg["break_seconds"], 120)
        self.assertIn("dhikr", cfg["game_rotation"])
        cfg["sit_minutes"] = 45
        self.assertTrue(config.save_config(cfg))
        loaded = config.load_config()
        self.assertEqual(loaded["sit_minutes"], 45)

    def test_validation_clamping_and_sanitization(self):
        cfg_path = config.get_config_path()
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        bad = {
            "sit_minutes": 9999,
            "break_seconds": 1,
            "theme": "invalid_theme",
            "typing_best_wpm": float("nan"),
            "unknown_key": "should_be_dropped",
            "game_rotation": ["memory", "typing"],
        }
        cfg_path.write_text(json.dumps(bad), encoding="utf-8")
        loaded = config.load_config()
        self.assertEqual(loaded["sit_minutes"], 180)
        self.assertEqual(loaded["break_seconds"], 30)
        self.assertEqual(loaded["theme"], "mosque_noor")
        self.assertEqual(loaded["typing_best_wpm"], 0.0)
        self.assertNotIn("unknown_key", loaded)
        # Legacy 'memory' migrates cleanly to 'dhikr'
        self.assertEqual(loaded["game_rotation"], ["dhikr", "typing"])

    def test_corrupt_json_never_crashes(self):
        cfg_path = config.get_config_path()
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text("{not valid json", encoding="utf-8")
        loaded = config.load_config()
        self.assertEqual(loaded, config.get_default_config())


class TestContentAndThemes(unittest.TestCase):
    def setUp(self):
        register_bundled_fonts()
        content.load()
        theme_manager.load()

    def test_content_counts_and_non_empty(self):
        self.assertTrue(content.is_loaded)
        self.assertEqual(len(content.get_all_duas()), 18)
        self.assertEqual(len(content.get_all_tasks()), 12)
        self.assertIsNotNone(content.get_dua())
        self.assertIsNotNone(content.get_dua_mirror())
        self.assertIsNotNone(content.get_task())
        self.assertIsNotNone(content.get_reminder())
        self.assertIsNotNone(content.get_typing_text())

    def test_themes_loaded_and_random(self):
        names = theme_manager.get_theme_names()
        self.assertEqual(len(names), 14)
        self.assertEqual(names[0][0], "mosque_noor")
        self.assertIn("bg_solid", theme_manager.get_random_theme())
        for tid, _ in names:
            t = theme_manager.get_theme(tid)
            qss = theme_manager.build_overlay_qss(t)
            self.assertIn("DuaArabic", qss)
            sqss = theme_manager.build_settings_qss(t)
            self.assertIn("QTabBar", sqss)

    def test_fonts_registered(self):
        self.assertEqual(arabic_family(), "Noto Naskh Arabic")
        self.assertTrue(bool(latin_family()))


class TestTimerAndSound(unittest.TestCase):
    def test_timer_lifecycle(self):
        t = SittingTimer(sit_minutes=5)
        self.assertEqual(t.sit_seconds, 300)
        t.start()
        self.assertTrue(t.is_running)
        t.pause()
        self.assertTrue(t.is_paused)
        t.resume()
        self.assertFalse(t.is_paused)
        self.assertEqual(t.elapsed_seconds, 0)
        t.update_sit_minutes(999)
        self.assertEqual(t.sit_seconds, 180 * 60)
        t.stop()
        time.sleep(0.05)

    def test_chime_synthesis_and_play(self):
        pcm = _synth_chime()
        self.assertGreater(len(pcm), 40000)
        chime_path = _chime_file()
        self.assertIsNotNone(chime_path)
        self.assertTrue(chime_path.exists())
        play_chime()  # Should never raise even in offscreen environment


class TestGames(unittest.TestCase):
    def setUp(self):
        register_bundled_fonts()
        content.load()
        theme_manager.load()
        self.theme = theme_manager.get_theme("mosque_noor")

    def test_typing_game_finish(self):
        g = TypingGame(mode="accuracy", theme=self.theme)
        results = []
        g.finished.connect(results.append)
        g._input.setText(g._target)
        _APP.processEvents()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["game"], "typing")
        self.assertEqual(results[0]["accuracy"], 100)
        g.stop()
        g.close()

    def test_math_game_finish(self):
        g = MathGame(theme=self.theme)
        results = []
        g.finished.connect(results.append)
        for idx, (_q, ans) in enumerate(g._questions):
            g._advancing = False
            g._current = idx
            g._answer.setText(str(ans))
            g._check()
        g._show_question()  # triggers _end when _current == len
        _APP.processEvents()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["score"], 5)
        g.stop()
        g.close()

    def test_posture_check_finish(self):
        g = PostureCheck(theme=self.theme)
        results = []
        g.finished.connect(results.append)
        for i in range(len(g.CHECKS)):
            g._toggle(i)
        _APP.processEvents()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["score"], len(g.CHECKS))
        g.close()

    def test_breathing_game_cycle_and_finish(self):
        g = BreathingGame(cycles=1, theme=self.theme)
        results = []
        g.finished.connect(results.append)
        for _ in range(16):
            g._tick()
        _APP.processEvents()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["cycles"], 1)
        self.assertIn("Complete", g._cycle_label.text())
        g.stop()
        g.close()

    def test_dhikr_game_finish(self):
        g = DhikrGame(theme=self.theme)
        results = []
        g.finished.connect(results.append)
        for r_idx, target in enumerate((33, 33, 34)):
            g._load_phrase(r_idx)
            for _ in range(target):
                g._on_tap()
        g._end()
        _APP.processEvents()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["rounds"], 3)
        g.stop()
        g.close()

    def test_reflex_game_smoke(self):
        g = ReflexGame(theme=self.theme)
        results = []
        g.finished.connect(results.append)
        g._next_round()
        g._awaiting = True
        g._user_tap(g._sequence[0])
        g._end()
        _APP.processEvents()
        self.assertEqual(len(results), 1)
        g.stop()
        g.close()


class TestWindowsAndTray(unittest.TestCase):
    def setUp(self):
        register_bundled_fonts()
        content.load()
        theme_manager.load()
        self.cfg = config.get_default_config()

    def test_overlay_enforce_lock_and_dismiss(self):
        c = dict(self.cfg)
        c["theme"] = "random"
        c["game_rotation"] = ["breathing"]
        ov = BreakOverlay(c)
        dismissed = []
        ov.dismissed.connect(dismissed.append)
        ov.show()
        # Locked initially
        self.assertFalse(ov._dismiss_btn.isEnabled())
        ov._dismiss()
        self.assertEqual(len(dismissed), 0)
        # Unlock via ring completion
        ov._on_ring_complete()
        self.assertTrue(ov._dismiss_btn.isEnabled())
        ov._dismiss()
        _APP.processEvents()
        self.assertEqual(len(dismissed), 1)

    def test_mirror_overlay_lifecycle(self):
        m = MirrorOverlay(
            theme_manager.get_theme("noor"),
            total_seconds=30,
            screen=_APP.primaryScreen(),
        )
        m.show()
        m._on_complete()
        self.assertFalse(m._done_label.isHidden())
        m.force_close()
        _APP.processEvents()

    def test_settings_window_save(self):
        sw = SettingsWindow(self.cfg)
        saved = []
        sw.config_saved.connect(saved.append)
        sw._sit_slider.setValue(40)
        sw._select_theme("fajr_dawn")
        sw._save()
        _APP.processEvents()
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["sit_minutes"], 40)
        self.assertEqual(saved[0]["theme"], "fajr_dawn")
        sw.close()

    def test_about_window_and_multitable_markdown(self):
        md = "| A | B |\n|---|---|\n| 1 | 2 |\n\n| C | D |\n|---|---|\n| 3 | **4** |"
        html = _md_to_html(md, theme_manager.get_theme("mosque_noor"))
        self.assertEqual(html.count("<th "), 2 * 2)  # both tables get <th> headers
        self.assertIn("<strong>4</strong>", html)
        aw = AboutWindow(self.cfg, version="1.1.0")
        aw.show()
        _APP.processEvents()
        aw.close()

    def test_tray_pause_and_break_status(self):
        toggled = []
        tray = TrayIcon(
            on_pause_resume=toggled.append,
            on_test_break=lambda: None,
            on_settings=lambda: None,
            on_about=lambda: None,
            on_quit=lambda: None,
        )
        tray.update_status(65, 1800)
        self.assertIn("01:05 elapsed", tray._status_action.text())
        tray._toggle_pause()
        self.assertEqual(toggled, [True])
        tray.update_status(65, 1800)
        self.assertIn("Paused", tray._status_action.text())
        tray.set_break_active(True)
        self.assertFalse(tray._pause_action.isEnabled())
        tray.update_status(65, 1800, on_break=True)
        self.assertIn("On break", tray._status_action.text())
        tray.set_break_active(False)
        self.assertTrue(tray._pause_action.isEnabled())
        tray.hide()


if __name__ == "__main__":
    unittest.main(verbosity=2)
