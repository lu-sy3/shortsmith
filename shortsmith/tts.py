"""Local text-to-speech adapters and timeline-accurate audio assembly.

Windows uses the built-in SAPI voice (no API key, no network).  macOS uses
``say`` and Linux uses ``espeak-ng`` when available.  The renderer still works
with ``--tts none`` — it emits a silent track so the MP4 is platform-valid.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path

SAMPLE_RATE = 44100
SAMPLE_WIDTH = 2
CHANNELS = 1
LEAD_IN = 0.18


class TTSError(RuntimeError):
    pass


@dataclass
class TTSClip:
    path: Path
    duration: float
    provider: str
    voice: str


def _powershell() -> str | None:
    for name in ("pwsh", "powershell"):
        exe = shutil.which(name)
        if exe:
            return exe
    if os.name == "nt":
        fallback = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        if fallback.exists():
            return str(fallback)
    return None


def probe_voices() -> list[dict[str, str]]:
    ps = _powershell()
    if not ps:
        return []
    command = (
        "Add-Type -AssemblyName System.Speech; "
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.GetInstalledVoices() | ForEach-Object { "
        "\"$($_.VoiceInfo.Name)|$($_.VoiceInfo.Culture)|$($_.VoiceInfo.Gender)\" }; "
        "$s.Dispose()"
    )
    try:
        result = subprocess.run(
            [ps, "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=20,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    voices = []
    for line in result.stdout.splitlines():
        parts = [part.strip() for part in line.split("|")]
        if len(parts) >= 3 and parts[0]:
            voices.append({"name": parts[0], "culture": parts[1], "gender": parts[2]})
    return voices


def _windows_script() -> str:
    return r"""param(
    [Parameter(Mandatory=$true)][string]$TextFile,
    [Parameter(Mandatory=$true)][string]$OutFile,
    [string]$Voice = "",
    [int]$Rate = 0
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$text = [System.IO.File]::ReadAllText($TextFile, [System.Text.Encoding]::UTF8)
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($Voice -and $Voice -ne 'auto') {
    $synth.SelectVoice($Voice)
}
$synth.Rate = $Rate
$synth.Volume = 100
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(
    44100,
    [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
    [System.Speech.AudioFormat.AudioChannel]::Mono
)
$synth.SetOutputToWaveFile($OutFile, $fmt)
try {
    $synth.Speak($text)
} finally {
    $synth.Dispose()
}
"""


def synthesize_windows(text: str, out_wav: Path, voice: str = "auto", rate: int = 0) -> None:
    ps = _powershell()
    if not ps:
        raise TTSError("PowerShell not found; Windows SAPI is unavailable")
    out_wav = out_wav.resolve()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="shortsmith_tts_") as tmp:
        tmp_path = Path(tmp)
        text_file = tmp_path / "line.txt"
        text_file.write_text(text, encoding="utf-8")
        script_file = tmp_path / "speak.ps1"
        script_file.write_text(_windows_script(), encoding="utf-8-sig")
        args = [
            ps,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_file),
            "-TextFile",
            str(text_file),
            "-OutFile",
            str(out_wav),
            "-Rate",
            str(rate),
        ]
        if voice and voice != "auto":
            args.extend(["-Voice", voice])
        result = subprocess.run(args, capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            # A named voice can be missing on another machine; fall back to default.
            if voice and voice != "auto":
                return synthesize_windows(text, out_wav, "auto", rate)
            raise TTSError(f"SAPI failed: {result.stderr.strip() or result.stdout.strip()}")
    if not out_wav.exists() or out_wav.stat().st_size < 128:
        raise TTSError("SAPI produced no audio")


def synthesize_macos(text: str, out_wav: Path, voice: str = "auto", rate: int = 0) -> None:
    say = shutil.which("say")
    if not say:
        raise TTSError("macOS 'say' not found")
    aiff = out_wav.with_suffix(".aiff")
    args = [say, "-o", str(aiff)]
    if voice and voice != "auto":
        args.extend(["-v", voice])
    # say's rate is words per minute; SAPI-like values are not comparable.
    if rate:
        args.extend(["-r", str(max(120, 180 + rate * 12))])
    args.append(text)
    result = subprocess.run(
        args, capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        raise TTSError(f"say failed: {result.stderr.strip()}")
    ffmpeg = ensure_ffmpeg()
    _run([ffmpeg, "-y", "-i", str(aiff), "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)])
    aiff.unlink(missing_ok=True)


def synthesize_espeak(text: str, out_wav: Path, voice: str = "auto", rate: int = 0) -> None:
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        raise TTSError("espeak-ng not found")
    args = [exe, "-w", str(out_wav), "-s", str(max(90, 165 + rate * 12))]
    if voice and voice != "auto":
        args.extend(["-v", voice])
    args.append(text)
    result = subprocess.run(
        args, capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        raise TTSError(f"espeak failed: {result.stderr.strip()}")


def synthesize_edge(text: str, out_wav: Path, voice: str = "auto", rate: int = 0) -> None:
    """Microsoft Edge neural TTS (free, online). Produces far better Chinese
    voices than SAPI. Requires the optional dependency ``edge-tts``."""
    try:
        import edge_tts
    except ImportError as exc:
        raise TTSError("edge-tts not installed; run: pip install edge-tts") from exc

    resolved = voice if voice and voice != "auto" else "zh-CN-XiaoxiaoNeural"
    rate_pct = max(-50, min(100, rate * 10))
    communicate = edge_tts.Communicate(text, resolved, rate=f"{rate_pct:+d}%")
    tmp_mp3 = out_wav.with_name(out_wav.stem + ".mp3")
    try:
        import asyncio

        asyncio.run(communicate.save(str(tmp_mp3)))
    except Exception as exc:
        raise TTSError(f"edge-tts failed: {exc}") from exc
    if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 128:
        raise TTSError("edge-tts produced no audio")
    ffmpeg = ensure_ffmpeg()
    _run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(tmp_mp3),
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ]
    )
    # keep tmp_mp3 as intermediate artifact; deleting files is not allowed here


def edge_voices() -> list[dict[str, str]]:
    """Return a small curated list of edge-tts voices (no network call)."""
    return [
        {"name": "zh-CN-XiaoxiaoNeural", "culture": "zh-CN", "gender": "Female"},
        {"name": "zh-CN-YunxiNeural", "culture": "zh-CN", "gender": "Male"},
        {"name": "zh-CN-YunjianNeural", "culture": "zh-CN", "gender": "Male"},
    ]

def _edge_available() -> bool:
    try:
        import edge_tts  # noqa: F401

        return True
    except ImportError:
        return False

def ensure_ffmpeg() -> str:
    env = os.environ.get("SHORTSMITH_FFMPEG")
    if env and Path(env).exists():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - environment dependent
        raise TTSError("ffmpeg not found; install imageio-ffmpeg or ffmpeg") from exc


def _run(args: list[str], timeout: int = 120) -> None:
    result = subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise TTSError(f"command failed ({args[0]}): {result.stderr.strip()[-800:]}")


def normalize_wav(src: Path, dst: Path) -> None:
    ffmpeg = ensure_ffmpeg()
    _run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(src),
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            str(CHANNELS),
            "-c:a",
            "pcm_s16le",
            str(dst),
        ]
    )


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as handle:
        frames = handle.getnframes()
        rate = handle.getframerate()
        return frames / float(rate) if rate else 0.0


def estimate_duration(text: str, lang: str = "zh") -> float:
    text = text.strip()
    if not text:
        return 2.0
    if lang == "zh":
        return max(2.2, len(text) / 4.6 + 0.8)
    return max(2.2, len(text.split()) / 2.6 + 0.8)


def synthesize(
    text: str,
    out_wav: Path,
    voice: str = "auto",
    rate: int = 0,
    provider: str = "auto",
) -> TTSClip:
    out_wav = out_wav.resolve()
    provider = provider.lower()
    if provider == "edge":
        synthesize_edge(text, out_wav, voice, rate)
        actual_provider = "edge-tts"
    elif (
        provider == "auto"
        and os.name == "nt"
        and not probe_voices()
        and _edge_available()
    ):
        # No SAPI voices installed and edge-tts importable: prefer neural voice.
        synthesize_edge(text, out_wav, voice, rate)
        actual_provider = "edge-tts"
    elif provider in ("auto", "windows", "sapi") and os.name == "nt":
        synthesize_windows(text, out_wav, voice, rate)
        actual_provider = "windows-sapi"
    elif provider in ("auto", "macos", "say") and sys.platform == "darwin":
        synthesize_macos(text, out_wav, voice, rate)
        actual_provider = "macos-say"
    elif provider in ("auto", "espeak") and (shutil.which("espeak-ng") or shutil.which("espeak")):
        synthesize_espeak(text, out_wav, voice, rate)
        actual_provider = "espeak"
    else:
        raise TTSError(f"no usable TTS provider for '{provider}' on this platform")

    normalized = out_wav.with_name(out_wav.stem + ".norm.wav")
    normalize_wav(out_wav, normalized)
    duration = wav_duration(normalized)
    if duration <= 0.05:
        raise TTSError("TTS returned an empty clip")
    return TTSClip(path=normalized, duration=duration, provider=actual_provider, voice=voice)


def build_master(
    clips: list[TTSClip | None],
    durations: list[float],
    out_wav: Path,
) -> float:
    """Concatenate clips into one WAV, padding each scene to its exact duration."""
    if len(clips) != len(durations):
        raise ValueError("clips and durations must have the same length")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    silence = b"\x00\x00" * int(SAMPLE_RATE * LEAD_IN)
    with wave.open(str(out_wav), "wb") as out:
        out.setnchannels(CHANNELS)
        out.setsampwidth(SAMPLE_WIDTH)
        out.setframerate(SAMPLE_RATE)
        for clip, duration in zip(clips, durations):
            out.writeframes(silence)
            written = len(silence) // (SAMPLE_WIDTH * CHANNELS)
            if clip is not None:
                with wave.open(str(clip.path), "rb") as src:
                    if (
                        src.getframerate() != SAMPLE_RATE
                        or src.getnchannels() != CHANNELS
                        or src.getsampwidth() != SAMPLE_WIDTH
                    ):
                        raise TTSError("TTS clip is not 44.1kHz/16-bit/mono")
                    frames = src.readframes(src.getnframes())
                out.writeframes(frames)
                written += len(frames) // (SAMPLE_WIDTH * CHANNELS)
            target = int(round(duration * SAMPLE_RATE))
            pad = max(0, target - written)
            out.writeframes(b"\x00\x00" * pad)
    return wav_duration(out_wav)
