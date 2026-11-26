"""Render a script into a vertical MP4 plus publishing assets."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import __version__
from .captions import build_cues, to_ass, to_srt
from .models import Script, load_script
from .scoring import score_script
from .tts import (
    LEAD_IN,
    TTSClip,
    TTSError,
    build_master,
    ensure_ffmpeg,
    estimate_duration,
    probe_voices,
    synthesize,
    wav_duration,
)
from .visuals import make_background, make_thumbnail

QUALITY = {
    "draft": {"width": 720, "height": 1280, "fps": 24, "crf": 22, "preset": "veryfast"},
    "final": {"width": 1080, "height": 1920, "fps": 30, "crf": 19, "preset": "medium"},
}


class RenderError(RuntimeError):
    pass


@dataclass
class RenderOptions:
    out_dir: Path
    quality: str = "draft"
    tts: str = "auto"
    voice: str = "auto"
    rate: int = 0
    seed: int = 7
    keep_work: bool = False
    width: int | None = None
    height: int | None = None
    fps: int | None = None
    dry_run: bool = False


@dataclass
class RenderResult:
    video: Path
    thumbnail: Path
    srt: Path
    ass: Path
    metadata: Path
    duration: float
    width: int
    height: int
    fps: int
    hook_score: int
    work_dir: Path
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "video": str(self.video),
            "thumbnail": str(self.thumbnail),
            "srt": str(self.srt),
            "ass": str(self.ass),
            "metadata": str(self.metadata),
            "duration_seconds": round(self.duration, 2),
            "resolution": f"{self.width}x{self.height}",
            "fps": self.fps,
            "hook_score": self.hook_score,
            "warnings": self.warnings,
        }


def _log(message: str) -> None:
    print(f"[shortsmith] {message}", flush=True)


def _run(args: list[str], cwd: Path | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    result = subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "").strip()[-1200:]
        raise RenderError(f"command failed: {' '.join(str(part) for part in args[:4])}...\n{tail}")
    return result


def ffmpeg_version(ffmpeg: str) -> str:
    try:
        result = subprocess.run(
            [ffmpeg, "-version"], capture_output=True, text=True, timeout=20, encoding="utf-8", errors="replace"
        )
        return (result.stdout or "").splitlines()[0].strip()
    except Exception:
        return "unknown"


def _has_filter(ffmpeg: str, name: str) -> bool:
    try:
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=20,
            encoding="utf-8",
            errors="replace",
        )
        return re.search(rf"\b{name}\b", result.stdout or "") is not None
    except Exception:
        return False


def _probe(video: Path, ffmpeg: str) -> dict[str, Any]:
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video)],
        capture_output=True,
        text=True,
        timeout=30,
        encoding="utf-8",
        errors="replace",
    )
    text = (result.stderr or "") + (result.stdout or "")
    duration = 0.0
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    if match:
        duration = int(match.group(1)) * 3600 + int(match.group(2)) * 60 + float(match.group(3))
    size = re.search(r"(\d{2,5})x(\d{2,5})", text)
    return {
        "duration": duration,
        "width": int(size.group(1)) if size else 0,
        "height": int(size.group(2)) if size else 0,
    }


def _resolve_quality(options: RenderOptions) -> dict[str, int | str]:
    preset = QUALITY.get(options.quality, QUALITY["draft"])
    return {
        "width": options.width or int(preset["width"]),
        "height": options.height or int(preset["height"]),
        "fps": options.fps or int(preset["fps"]),
        "crf": int(preset["crf"]),
        "preset": str(preset["preset"]),
    }


def _choose_tts(script: Script, options: RenderOptions) -> str:
    if options.tts.lower() in ("none", "off", "silent"):
        return "none"
    if options.tts.lower() != "auto":
        return options.tts.lower()
    if os.name == "nt":
        return "windows"
    if hasattr(os, "uname") and os.uname().sysname == "Darwin":
        return "macos"
    for name in ("espeak-ng", "espeak"):
        if shutil.which(name):
            return "espeak"
    return "none"


def _synthesize_scenes(
    script: Script,
    work: Path,
    options: RenderOptions,
    warnings: list[str],
) -> tuple[list[TTSClip | None], list[float], list[str]]:
    provider = _choose_tts(script, options)
    clips: list[TTSClip | None] = []
    durations: list[float] = []
    providers: list[str] = []
    if provider != "none":
        voices = probe_voices()
        if provider == "windows" and not voices:
            warnings.append("No SAPI voices detected; rendering a silent track.")
            provider = "none"

    for index, scene in enumerate(script.scenes):
        base = scene.duration or estimate_duration(scene.text, script.lang)
        clip: TTSClip | None = None
        if provider != "none":
            try:
                _log(f"voice {index + 1}/{len(script.scenes)} ({provider})")
                clip = synthesize(
                    scene.text,
                    work / f"voice_{index:02d}.wav",
                    voice=options.voice,
                    rate=options.rate,
                    provider=provider,
                )
                providers.append(clip.provider)
            except (TTSError, OSError, subprocess.TimeoutExpired) as exc:
                warnings.append(f"Scene {index + 1}: TTS failed ({exc}); using silence.")
                clip = None
        if clip is not None:
            base = max(base, clip.duration + LEAD_IN + 0.25)
        durations.append(round(max(1.0, base), 3))
        clips.append(clip)
    return clips, durations, providers


def render_script(script_path: str | Path, options: RenderOptions) -> RenderResult:
    script_path = Path(script_path)
    script = load_script(script_path)
    quality = _resolve_quality(options)
    width, height, fps = int(quality["width"]), int(quality["height"]), int(quality["fps"])
    out_dir = Path(options.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / ".shortsmith-work"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)

    warnings: list[str] = []
    _log(f"script: {script.title} ({len(script.scenes)} scenes, {script.format})")
    _log(f"target: {width}x{height} @ {fps}fps, quality={options.quality}")

    ffmpeg = ensure_ffmpeg()
    _log(f"ffmpeg: {ffmpeg}")

    clips, durations, providers = _synthesize_scenes(script, work, options, warnings)
    total = round(sum(durations), 3)
    _log(f"timeline: {total:.2f}s")

    if options.dry_run:
        result = RenderResult(
            video=out_dir / "video.mp4",
            thumbnail=out_dir / "thumbnail.jpg",
            srt=out_dir / "captions.srt",
            ass=out_dir / "captions.ass",
            metadata=out_dir / "metadata.json",
            duration=total,
            width=width,
            height=height,
            fps=fps,
            hook_score=score_script(script)["total"],
            work_dir=work,
            warnings=warnings,
        )
        return result

    # Audio is built first so captions and video share one timeline.
    _log("building audio track")
    master_audio = work / "master.wav"
    build_master(clips, durations, master_audio)
    total = wav_duration(master_audio)

    # Backgrounds.
    _log("drawing backgrounds")
    backgrounds: list[Path] = []
    for index, scene in enumerate(script.scenes):
        bg = work / f"bg_{index:02d}.jpg"
        make_background(
            scene,
            index,
            len(script.scenes),
            script.title,
            bg,
            width=width,
            height=height,
            seed=options.seed,
        )
        backgrounds.append(bg)

    # Per-scene motion clips.
    _log("rendering motion clips")
    clip_paths: list[Path] = []
    for index, (bg, duration) in enumerate(zip(backgrounds, durations)):
        frames = max(1, int(round(duration * fps)))
        zoom_in = index % 2 == 0
        z_expr = "min(1.025+0.00040*on,1.10)" if zoom_in else "max(1.10-0.00040*on,1.025)"
        vf = (
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={width}x{height}:fps={fps},format=yuv420p"
        )
        clip = work / f"clip_{index:03d}.mp4"
        _run(
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(bg),
                "-vf",
                vf,
                "-frames:v",
                str(frames),
                "-c:v",
                "libx264",
                "-preset",
                str(quality["preset"]),
                "-crf",
                str(quality["crf"]),
                "-pix_fmt",
                "yuv420p",
                str(clip),
            ]
        )
        clip_paths.append(clip)

    concat_file = work / "concat.txt"
    concat_file.write_text(
        "\n".join(f"file '{clip.name}'" for clip in clip_paths) + "\n",
        encoding="utf-8",
    )
    silent_video = work / "silent.mp4"
    _log("joining scenes")
    _run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", concat_file.name, "-c", "copy", silent_video.name], cwd=work)

    # Captions.
    _log("building captions")
    cues = build_cues(script, durations)
    srt_path = out_dir / "captions.srt"
    ass_path = out_dir / "captions.ass"
    srt_path.write_text(to_srt(cues), encoding="utf-8")
    ass_text = to_ass(script, cues, total, width=width, height=height, durations=durations)
    ass_path.write_text(ass_text, encoding="utf-8")
    (work / "subs.ass").write_text(ass_text, encoding="utf-8")

    # Final mux with burned-in captions.
    _log("muxing final video")
    video_path = out_dir / "video.mp4"
    subtitle_filter = "ass=subs.ass"
    if not _has_filter(ffmpeg, "ass"):
        warnings.append("ffmpeg build lacks the 'ass' filter; exporting without burned-in captions.")
        subtitle_filter = "null"
    _run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            silent_video.name,
            "-i",
            master_audio.name,
            "-vf",
            subtitle_filter,
            "-c:v",
            "libx264",
            "-preset",
            str(quality["preset"]),
            "-crf",
            str(quality["crf"]),
            "-pix_fmt",
            "yuv420p",
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar",
            "48000",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(video_path),
        ],
        cwd=work,
    )

    score = score_script(script)
    thumbnail = out_dir / "thumbnail.jpg"
    # Thumbnails are always delivered at full publishing resolution.
    make_thumbnail(script, thumbnail, width=1080, height=1920, hook_score=score["total"], seed=options.seed)

    probe = _probe(video_path, ffmpeg)
    if probe["duration"] <= 0:
        warnings.append("Could not probe final duration with ffmpeg.")
    if probe["width"] and (probe["width"], probe["height"]) != (width, height):
        warnings.append(f"Probed resolution {probe['width']}x{probe['height']} differs from target.")

    metadata = out_dir / "metadata.json"
    assets = {
        "video": video_path.name,
        "thumbnail": thumbnail.name,
        "captions_srt": srt_path.name,
        "captions_ass": ass_path.name,
    }
    meta = {
        "generator": f"ShortSmith {__version__}",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "script": script.to_dict(),
        "duration_seconds": round(probe["duration"] or total, 2),
        "resolution": f"{width}x{height}",
        "fps": fps,
        "providers": sorted(set(providers)) or ["silent"],
        "hook_score": score,
        "assets": assets,
        "platform_copy": _platform_copy(script),
    }
    metadata.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_publish_kit(out_dir, script, score, assets)

    if not options.keep_work:
        shutil.rmtree(work, ignore_errors=True)

    _log(f"done: {video_path}")
    return RenderResult(
        video=video_path,
        thumbnail=thumbnail,
        srt=srt_path,
        ass=ass_path,
        metadata=metadata,
        duration=round(probe["duration"] or total, 2),
        width=width,
        height=height,
        fps=fps,
        hook_score=score["total"],
        work_dir=work,
        warnings=warnings,
    )


def _platform_copy(script: Script) -> dict[str, Any]:
    first = script.hook or script.scenes[0].text
    tags = " ".join(script.hashtags)
    return {
        "youtube_shorts": {
            "title": script.title[:100],
            "description": f"{first}\n\n{script.cta}\n\n{tags}".strip(),
            "hashtags": script.hashtags[:3],
        },
        "tiktok": {
            "caption": f"{script.title}\n{tags}"[:2200],
            "hashtags": script.hashtags,
        },
        "douyin": {
            "caption": f"{script.title} {tags}"[:1000],
            "hashtags": script.hashtags,
        },
    }


def _write_publish_kit(out_dir: Path, script: Script, score: dict[str, Any], assets: dict[str, str]) -> None:
    tags = " ".join(script.hashtags)
    lines = [
        f"# Publish kit — {script.title}",
        "",
        "> AI-assisted content. Check the rules of each platform before publishing, and disclose synthetic media where required.",
        "",
        "## Files",
        "",
    ]
    for key, value in assets.items():
        lines.append(f"- **{key}**: `{value}`")
    lines += [
        "",
        "## Title options",
        "",
        f"1. {script.title}",
        f"2. {script.hook[:60]}",
        f"3. {script.cta[:60]}",
        "",
        "## Description",
        "",
        script.hook,
        "",
        script.cta,
        "",
        tags,
        "",
        "## Hook score",
        "",
        f"**{score['total']}/100** (editorial heuristic, not a performance guarantee)",
        "",
    ]
    for suggestion in score["suggestions"]:
        lines.append(f"- {suggestion}")
    lines += [
        "",
        "## Pre-publish checklist",
        "",
        "- [ ] Watch the full video once with sound and once muted.",
        "- [ ] Confirm captions do not cover faces, products, or platform UI.",
        "- [ ] Add the platform's AI-generated / synthetic-media label if required.",
        "- [ ] Do not claim guaranteed income, medical outcomes, or unverified facts.",
        "- [ ] Use licensed music only; this render contains voice-over and no music.",
        "- [ ] Post the native 9:16 file; do not re-upload a watermarked version.",
        "",
        "## Platform notes",
        "",
        "- **YouTube Shorts**: <= 3 minutes; include `#Shorts`; add an altered-content disclosure when realistic synthetic media is used.",
        "- **TikTok**: AI-generated labels are required for realistic synthetic media; avoid misleading financial claims.",
        "- **Douyin / 视频号**: 9:16, 1080x1920 preferred; follow AIGC labeling and advertising-law requirements.",
        "",
    ]
    (out_dir / "publish.md").write_text("\n".join(lines), encoding="utf-8")
    (out_dir / "caption.txt").write_text(f"{script.title}\n\n{script.hook}\n\n{tags}\n", encoding="utf-8")
