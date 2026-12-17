"""
QiyamBreak - Notification Chime
A soft two-tone "glass chime" (sine + partials, fast attack, ~1.8s decay),
synthesized to a 16-bit WAV at first run when no bundled sound exists.
No network, no assets beyond this one file.
"""

import os
import struct
import sys
import tempfile
import wave
from math import cos as _cos, pi as _PI
from pathlib import Path

from PyQt6.QtCore import QUrl

try:
    from PyQt6.QtMultimedia import QSoundEffect
    _HAS_MULTIMEDIA = True
except ImportError:  # pragma: no cover — QtMultimedia missing from a minimal build
    QSoundEffect = None
    _HAS_MULTIMEDIA = False

_bundled_sounds_dir = Path(__file__).parent / "assets" / "sounds"
_chime_path: Path | None = None
_effect: QSoundEffect | None = None


def _synth_chime() -> bytes:
    """
    Render a gentle two-note chime: E5 (659 Hz) then G#5 (830.6 Hz),
    with a shimmering octave partial. 22 kHz mono, 16-bit PCM.
    """
    sample_rate = 22050
    total_samples = int(sample_rate * 2.2)
    samples = [0.0] * total_samples

    def add_tone(freq: float, start_sec: float, dur_sec: float, gain: float,
                  partial_gain: float = 0.35) -> None:
        n0 = int(start_sec * sample_rate)
        n1 = min(total_samples, n0 + int(dur_sec * sample_rate))
        for i in range(n0, n1):
            t = (i - n0) / sample_rate
            env = min(1.0, t / 0.02) * (0.15 ** (t / max(dur_sec, 1e-6)))
            v = (
                gain * (0.55 * _cos(2 * _PI * freq * t)
                         + partial_gain * _cos(2 * _PI * freq * 2 * t))
            )
            samples[i] += v * env

    add_tone(659.25, 0.00, 1.4, 0.55)   # E5
    add_tone(830.61, 0.28, 1.7, 0.45)   # G#5
    add_tone(1318.5, 0.55, 1.2, 0.18)   # E6 shimmer

    # Normalize to ~90% of full scale
    peak = max(abs(s) for s in samples) or 1.0
    norm = 0.9 / peak
    out = bytearray()
    for s in samples:
        out += struct.pack("<h", int(max(-1.0, min(1.0, s * norm)) * 32767))
    return bytes(out)


def _write_wav(path: Path, pcm: bytes, sample_rate: int = 22050) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm)


def _candidate_sound_dirs() -> list[Path]:
    """Writable sound cache locations (bundled read-only dir is checked separately)."""
    dirs: list[Path] = []
    if not getattr(sys, "frozen", False):
        dirs.append(_bundled_sounds_dir)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    dirs.append(base / "QiyamBreak" / "sounds")
    dirs.append(Path(tempfile.gettempdir()) / "QiyamBreak")
    return dirs


def _chime_file() -> Path | None:
    """Return a playable chime path, synthesizing it if missing."""
    global _chime_path
    bundled = _bundled_sounds_dir / "chime.wav"
    try:
        if bundled.exists() and bundled.stat().st_size > 1024:
            _chime_path = bundled
            return bundled
    except OSError:
        pass

    for d in _candidate_sound_dirs():
        target = d / "chime.wav"
        try:
            if target.exists() and target.stat().st_size > 1024:
                _chime_path = target
                return target
            d.mkdir(parents=True, exist_ok=True)
            tmp = d / "chime.tmp"
            _write_wav(tmp, _synth_chime())
            tmp.replace(target)
            _chime_path = target
            return target
        except OSError:
            continue
    return None


def play_chime() -> None:
    """Play the break chime. No-op if unavailable or sound is off (caller checks)."""
    global _effect
    if not _HAS_MULTIMEDIA or QSoundEffect is None:
        return
    try:
        path = _chime_file()
        if path is None:
            return
        if _effect is None:
            _effect = QSoundEffect()
        _effect.setSource(QUrl.fromLocalFile(str(path)))
        _effect.setVolume(0.7)
        _effect.stop()
        _effect.play()
    except Exception:
        pass


def preload() -> None:
    """Force chime synthesis at startup so the break moment is never late."""
    _chime_file()
