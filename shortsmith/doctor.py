"""Environment diagnostics used by ``shortsmith doctor``."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from typing import Any

from .tts import ensure_ffmpeg, probe_voices
from .visuals import find_font


def _ffmpeg_info() -> dict[str, Any]:
    info: dict[str, Any] = {"ok": False, "path": None, "version": None, "libass": False}
    try:
        ffmpeg = ensure_ffmpeg()
        result = subprocess.run(
            [ffmpeg, "-version"], capture_output=True, text=True, timeout=20, encoding="utf-8", errors="replace"
        )
        filters = subprocess.run(
            [ffmpeg, "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=20,
            encoding="utf-8",
            errors="replace",
        )
        info.update(
            {
                "ok": result.returncode == 0,
                "path": ffmpeg,
                "version": (result.stdout or "").splitlines()[0].strip() if result.stdout else "",
                "libass": " ass " in f" {filters.stdout} ",
            }
        )
    except Exception as exc:
        info["error"] = str(exc)
    return info


def run_doctor() -> dict[str, Any]:
    font = None
    font_error = None
    try:
        font = find_font()
    except Exception as exc:
        font_error = str(exc)
    voices = probe_voices()
    packages = {}
    for name in ("PIL", "numpy", "imageio_ffmpeg"):
        try:
            module = __import__(name)
            packages[name] = getattr(module, "__version__", "installed")
        except Exception:
            packages[name] = None
    ffmpeg = _ffmpeg_info()
    ok = bool(ffmpeg["ok"] and font and packages.get("PIL") and packages.get("numpy"))
    return {
        "ok": ok,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "packages": packages,
        "ffmpeg": ffmpeg,
        "font": font,
        "font_error": font_error,
        "tts_voices": voices,
        "tts_provider": "windows-sapi" if os.name == "nt" else ("macos-say" if sys.platform == "darwin" else ("espeak" if shutil.which("espeak-ng") or shutil.which("espeak") else None)),
        "notes": [],
    }


def print_doctor(info: dict[str, Any]) -> None:
    status = "OK" if info["ok"] else "NEEDS ATTENTION"
    print(f"ShortSmith doctor: {status}")
    print(f"  platform : {info['platform']}")
    print(f"  python   : {info['python']}")
    print(f"  pillow   : {info['packages'].get('PIL')}")
    print(f"  numpy    : {info['packages'].get('numpy')}")
    print(f"  ffmpeg   : {info['ffmpeg'].get('path')}")
    print(f"             {info['ffmpeg'].get('version')}")
    print(f"  libass   : {info['ffmpeg'].get('libass')}")
    print(f"  font     : {info['font']}")
    print(f"  tts      : {info['tts_provider']} ({len(info['tts_voices'])} voices)")
    for voice in info["tts_voices"][:6]:
        print(f"             - {voice['name']} [{voice['culture']}]")
    if info.get("font_error"):
        print(f"  font err : {info['font_error']}")
    if not info["ok"]:
        print("\nFix the items above, then run `shortsmith doctor` again.")
        print("Quick fix: python -m pip install Pillow numpy imageio-ffmpeg")
    print("\nJSON:")
    print(json.dumps(info, ensure_ascii=False, indent=2))
