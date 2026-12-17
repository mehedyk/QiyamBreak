"""Offscreen smoke test for QiyamBreak v1.1 — exercises every module without a display."""
import os
import sys
import random
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Keep tests isolated from real user config
_tmp_cfg = tempfile.mkdtemp(prefix="qiyambreak_smoke_")
if sys.platform == "win32":
    os.environ["APPDATA"] = _tmp_cfg
else:
    os.environ["XDG_CONFIG_HOME"] = _tmp_cfg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
app = QApplication([])

from config import load_config
from content_loader import content
from theme_manager import theme_manager
from fonts import register_bundled_fonts
from sound import _synth_chime, _chime_file

register_bundled_fonts()
content.load()
theme_manager.load()
random.seed(7)

cfg = load_config()
print("default theme:", cfg["theme"], "| rotation:", cfg["game_rotation"])

# ── Overlay with each of the 6 games ─────────────────────────────────────────
from overlay import BreakOverlay, MirrorOverlay
for game in ["typing", "reflex", "math", "breathing", "posture", "dhikr"]:
    c2 = dict(cfg)
    c2["game_rotation"] = [game]
    c2["theme"] = "mosque_noor"
    ov = BreakOverlay(config=c2)
    ov.show()
    ov._ring.start_countdown(1)
    app.processEvents()
    print(f"  overlay[{game:8}] OK")
    ov._dismissed_flag = True
    ov.close()

# ── Mirror overlay + ring completion ─────────────────────────────────────────
m = MirrorOverlay(theme_manager.get_theme("mosque_noor"), 1, app.primaryScreen())
m.show()
m._on_complete()
app.processEvents()
m.force_close()
print("  MirrorOverlay OK")

# ── All 14 themes build a valid overlay ──────────────────────────────────────
for tid, _ in theme_manager.get_theme_names():
    c2 = dict(cfg)
    c2["theme"] = tid
    c2["game_rotation"] = ["breathing"]
    ov = BreakOverlay(config=c2)
    ov.show()
    ov._dismissed_flag = True
    ov.close()
print("  all 14 themes OK")

# ── Chime synthesis ──────────────────────────────────────────────────────────
print("  chime bytes:", len(_synth_chime()))
print("  chime file:", _chime_file())

# ── Settings window (swatch grid) + About window ─────────────────────────────
from settings import SettingsWindow
sw = SettingsWindow(cfg)
sw.show()
sw.close()
print("  SettingsWindow OK")

from about import AboutWindow
aw = AboutWindow(cfg, version="1.1.0")
aw.show()
aw.close()
print("  AboutWindow OK")

# ── Games standalone (no overlay) ────────────────────────────────────────────
from games import DhikrGame
d = DhikrGame(theme=theme_manager.get_theme("mosque_noor"))
d.show()
for _ in range(33):
    d._on_tap()
d.show()  # auto-advance after round
app.processEvents()
print("  DhikrGame OK")

# ── Content counts ────────────────────────────────────────────────────────────
print("  duas:", len(content.get_all_duas()), "reminders:", len(content._reminders))

print("SMOKE PASS")
