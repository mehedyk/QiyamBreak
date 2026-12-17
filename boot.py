"""
QiyamBreak - Autostart (start_on_boot)
Registers/unregisters the app to launch at login:
  • Windows → HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run
  • Linux/macOS → ~/.config/autostart/qiyambreak.desktop
Best-effort: never raises, returns True/False.
"""

import os
import sys
from pathlib import Path


def _app_command() -> str:
    """Quoted command that launches the current build (frozen exe or python main.py)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = Path(sys.executable)
    if sys.platform == "win32":
        pyw = exe.with_name("pythonw.exe")
        if pyw.exists():
            exe = pyw
    return f'"{exe}" "{Path(__file__).parent / "main.py"}"'


def set_start_on_boot(enabled: bool) -> bool:
    try:
        if sys.platform == "win32":
            return _win_set(enabled)
        else:
            return _posix_set(enabled)
    except OSError:
        return False


def is_start_on_boot() -> bool:
    try:
        if sys.platform == "win32":
            return _win_get()
        else:
            return _posix_get()
    except OSError:
        return False


# ── Windows ─────────────────────────────────────────────────────────────────

_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_REG_NAME = "QiyamBreak"


def _win_set(enabled: bool) -> bool:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG_PATH, 0,
                        winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, _REG_NAME, 0, winreg.REG_SZ, _app_command())
        else:
            try:
                winreg.DeleteValue(key, _REG_NAME)
            except FileNotFoundError:
                pass
    return True


def _win_get() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG_PATH) as key:
            winreg.QueryValueEx(key, _REG_NAME)
            return True
    except OSError:
        return False


# ── POSIX (.desktop autostart) ──────────────────────────────────────────────

def _desktop_file() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME",
                               str(Path.home() / ".config"))) / "autostart"
    return base / "qiyambreak.desktop"


def _posix_set(enabled: bool) -> bool:
    f = _desktop_file()
    if enabled:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=QiyamBreak\n"
            "Comment=Muslim-friendly sitting break reminder\n"
            "Exec=" + _app_command() + "\n"
            "Terminal=false\n"
            "X-GNOME-Autostart-enabled=true\n",
            encoding="utf-8",
        )
    else:
        try:
            f.unlink()
        except FileNotFoundError:
            pass
    return True


def _posix_get() -> bool:
    return _desktop_file().exists()
