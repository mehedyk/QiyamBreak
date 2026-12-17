"""
QiyamBreak - Bundled Fonts
Registers the shipped Arabic fonts with Qt so the two calligraphic
typefaces always render, even on machines with no Arabic font installed.

Fonts are looked up relative to both a source checkout (dev) and a
PyInstaller single-file build (sys._MEIPASS temp dir).
"""

from pathlib import Path

from PyQt6.QtGui import QFontDatabase

_registered = False

def _font_dirs() -> list[Path]:
    """All plausible locations of the bundled fonts/ directory."""
    dirs: list[Path] = []
    here = Path(__file__).parent
    dirs.append(here / "assets" / "fonts")
    # PyInstaller single-file build
    meipass = getattr(__import__("sys"), "_MEIPASS", None)
    if meipass:
        dirs.append(Path(meipass) / "assets" / "fonts")
    # PyInstaller onedir build (assets next to the exe)
    dirs.append(here.parent / "assets" / "fonts")
    return dirs


def register_bundled_fonts() -> None:
    """
    Add every bundled .ttf/.otf to the application font database.
    Safe to call more than once (skips after the first successful call).
    """
    global _registered
    if _registered:
        return

    added = 0
    for d in _font_dirs():
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            if f.suffix.lower() in (".ttf", ".otf", ".ttc"):
                # Static API in PyQt6 — returns a handle, -1 on failure
                if QFontDatabase.addApplicationFont(str(f)) != -1:
                    added += 1
    if added:
        _registered = True


def arabic_family() -> str:
    """Primary Arabic font family name (Naskh preferred, Sans fallback)."""
    return "Noto Naskh Arabic"


def arabic_family_fallback() -> str:
    return "Noto Sans Arabic"


def latin_family() -> str:
    """The Latin UI face, falling back to platform defaults."""
    return "Segoe UI"


def monospace_family() -> str:
    return "Consolas"
