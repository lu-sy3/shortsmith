"""Caption chunking, SRT export, and ASS styling for vertical video."""

from __future__ import annotations

import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass

from .models import Script

CJK_PUNCT = "，。！？；：、"
TOKEN_RE = re.compile(rf"[^{CJK_PUNCT}\s]+[{CJK_PUNCT}]?|[^\s]+")


@dataclass
class Cue:
    index: int
    scene_id: str
    text: str
    start: float
    end: float
    accent: str = "#FFD166"
    label: str = ""
    emphasis: tuple[str, ...] = ()

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


def _strip_markup(text: str) -> str:
    return text.replace("**", "").strip()


def _measure(text: str, lang: str) -> float:
    text = _strip_markup(text)
    if lang == "zh":
        # CJK characters count as 1; each Latin run counts as roughly half.
        cjk = len(re.findall(r"[\u3400-\u9fff]", text))
        latin = len(re.findall(r"[A-Za-z0-9]+", text))
        return cjk + latin * 0.65
    return float(len(re.sub(r"\s+", " ", text).strip()))


def _hard_split(token: str, max_units: float) -> list[str]:
    if len(token) <= max_units:
        return [token]
    out: list[str] = []
    current = ""
    for char in token:
        current += char
        if len(current) >= max_units:
            out.append(current)
            current = ""
    if current:
        out.append(current)
    return out


def split_caption(text: str, lang: str = "zh", max_units: float | None = None) -> list[str]:
    """Split a caption into short, readable cards without losing emphasis marks."""
    text = (text or "").strip()
    if not text:
        return []
    limit = max_units if max_units is not None else (14 if lang == "zh" else 30)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    chunks: list[str] = []

    for line in lines:
        tokens = TOKEN_RE.findall(line)
        current = ""
        for token in tokens:
            candidate = f"{current}{token}" if current else token
            if _measure(candidate, lang) <= limit:
                current = candidate
                continue
            if current:
                chunks.append(current.strip())
            if _measure(token, lang) > limit:
                pieces = _hard_split(token, limit)
                chunks.extend(p.strip() for p in pieces[:-1] if p.strip())
                current = pieces[-1].strip()
            else:
                current = token.strip()
        if current:
            chunks.append(current.strip())

    return [chunk for chunk in chunks if _strip_markup(chunk)]


def build_cues(script: Script, durations: list[float], max_units: float | None = None) -> list[Cue]:
    if len(durations) != len(script.scenes):
        raise ValueError("durations must match scenes")
    cues: list[Cue] = []
    cursor = 0.0
    index = 0
    for scene, duration in zip(script.scenes, durations):
        parts = split_caption(scene.caption_text, script.lang, max_units=max_units)
        if not parts:
            parts = [scene.text[:40]]
        available = max(0.6, duration - 0.10)
        weights = [max(1.0, _measure(part, script.lang)) for part in parts]
        weight_sum = sum(weights)
        # Keep at least 0.9s per card; merge cards if the scene is too tight.
        while len(parts) > 1 and available / len(parts) < 0.9:
            parts = [f"{parts[0]} {parts[1]}", *parts[2:]]
            weights = [max(1.0, _measure(part, script.lang)) for part in parts]
            weight_sum = sum(weights)
        elapsed = 0.0
        for i, (part, weight) in enumerate(zip(parts, weights)):
            share = available * (weight / weight_sum)
            start = cursor + 0.05 + elapsed
            end = cursor + 0.05 + elapsed + max(0.55, share - 0.03)
            cues.append(
                Cue(
                    index=index,
                    scene_id=scene.id,
                    text=part,
                    start=start,
                    end=min(cursor + duration - 0.05, end),
                    accent=scene.accent,
                    label=scene.label,
                    emphasis=tuple(scene.emphasis),
                )
            )
            elapsed += share
            index += 1
        cursor += duration
    return cues


def _srt_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    whole = int(secs)
    millis = int(round((secs - whole) * 1000))
    if millis >= 1000:
        whole += 1
        millis -= 1000
    return f"{int(hours):02d}:{int(minutes):02d}:{whole:02d},{millis:03d}"


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    centis = int(round((secs - int(secs)) * 100))
    whole = int(secs)
    if centis >= 100:
        whole += 1
        centis -= 100
    return f"{int(hours)}:{int(minutes):02d}:{whole:02d}.{centis:02d}"


def to_srt(cues: Iterable[Cue]) -> str:
    blocks = []
    for cue in cues:
        title = cue.label.strip()
        prefix = f"[{title}] " if title else ""
        blocks.append(
            f"{cue.index + 1}\n{_srt_time(cue.start)} --> {_srt_time(cue.end)}\n"
            f"{prefix}{_strip_markup(cue.text)}\n"
        )
    return "\n".join(blocks)


def _hex_to_ass(hex_color: str, alpha: int = 0) -> str:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
    return f"&H{alpha:02X}{b:02X}{g:02X}{r:02X}"


def _escape_ass(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def _stylize(text: str, emphasis: tuple[str, ...], accent: str) -> str:
    """Turn **term** and scene.emphasis into ASS inline accent colors."""
    accent_tag = _hex_to_ass(accent)
    white = "&H00FFFFFF"
    text = _escape_ass(text)
    text = re.sub(
        r"\*\*(.+?)\*\*",
        lambda m: f"{{\\c{accent_tag}}}{m.group(1)}{{\\c{white}}}",
        text,
    )
    for term in emphasis:
        term = _escape_ass(term.strip())
        if not term or "{" in term:
            continue
        text = text.replace(term, f"{{\\c{accent_tag}}}{term}{{\\c{white}}}")
    return text.replace("\n", "\\N")


def to_ass(
    script: Script,
    cues: list[Cue],
    total_duration: float,
    width: int = 1080,
    height: int = 1920,
    durations: list[float] | None = None,
) -> str:
    accent = "#FFD166"
    if script.lang == "zh":
        font = "Microsoft YaHei" if sys.platform == "win32" else ("PingFang SC" if sys.platform == "darwin" else "Noto Sans CJK SC")
    else:
        font = "Arial" if sys.platform == "win32" else "DejaVu Sans"
    # Always author subtitles on a 1080x1920 canvas. libass scales the whole
    # script to the output frame, so draft (720x1280) and final (1080x1920)
    # renders share exactly the same layout.
    header = f"""[Script Info]
; Generated by ShortSmith
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{font},86,&H00FFFFFF,&H000000FF,&H00101010,&HAA101010,-1,0,0,0,100,100,0,0,1,6,2,2,88,88,300,1
Style: Kicker,{font},36,&H0066D1FF,&H000000FF,&H00101010,&HAA101010,-1,0,0,0,100,100,3,0,3,4,0,7,88,88,84,1
Style: Footer,{font},30,&H99FFFFFF,&H000000FF,&H00101010,&HAA101010,0,0,0,0,100,100,1,0,1,3,0,2,88,88,52,1
Style: SceneNo,Arial,110,&H22FFFFFF,&H000000FF,&H00101010,&HAA101010,-1,0,0,0,100,100,0,0,1,3,0,7,60,60,72,1
Style: Progress,Arial,20,&H00FFFFFF,&H000000FF,&H00101010,&HAA101010,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []

    # Top progress track and a segmented fill (libass-safe; no animated clip needed).
    events.append(
        f"Dialogue: 1,0:00:00.00,{_ass_time(total_duration)},Progress,,0,0,0,,"
        f"{{\\an7\\pos(72,64)\\p1\\c&H55FFFFFF&}}m 0 0 l 936 0 936 6 0 6{{\\p0}}"
    )
    segments = 80
    for i in range(segments):
        start = total_duration * i / segments
        end = total_duration * (i + 1) / segments
        bar_width = 936 * (i + 1) / segments
        events.append(
            f"Dialogue: 2,{_ass_time(start)},{_ass_time(end)},Progress,,0,0,0,,"
            f"{{\\an7\\pos(72,64)\\p1\\c{_hex_to_ass(accent)}&}}"
            f"m 0 0 l {bar_width:.1f} 0 {bar_width:.1f} 6 0 6{{\\p0}}"
        )

    # Scene kickers.
    cursor = 0.0
    for i, scene in enumerate(script.scenes):
        duration = durations[i] if durations and i < len(durations) else cues_for_scene(cues, scene.id, cursor)
        label = (scene.label or f"SCENE {i + 1:02d}").upper()
        events.append(
            f"Dialogue: 3,{_ass_time(cursor + 0.04)},{_ass_time(cursor + max(0.7, duration - 0.08))},Kicker,,0,0,0,,"
            f"{{\\an7\\pos(88,112)\\fad(180,120)\\c{_hex_to_ass(scene.accent)}&}}"
            f"{i + 1:02d} / {_escape_ass(label)}"
        )
        cursor += duration

    # Caption cards.
    for cue in cues:
        styled = _stylize(cue.text, cue.emphasis, cue.accent)
        events.append(
            f"Dialogue: 4,{_ass_time(cue.start)},{_ass_time(cue.end)},Caption,,0,0,0,,"
            f"{{\\an2\\pos(540,1512)\\fad(90,70)\\fscx94\\fscy94"
            f"\\t(0,110,\\fscx100\\fscy100)\\q2}}{styled}"
        )

    # Persistent footer + final CTA.
    events.append(
        f"Dialogue: 5,0:00:00.00,{_ass_time(total_duration)},Footer,,0,0,0,,"
        f"{{\\an2\\pos(540,1838)\\fad(200,0)}}SHORTSMITH  /  {_escape_ass(script.format.upper())}"
    )
    if script.cta:
        start = max(0.0, total_duration - min(5.5, total_duration * 0.3))
        events.append(
            f"Dialogue: 6,{_ass_time(start)},{_ass_time(total_duration)},Footer,,0,0,0,,"
            f"{{\\an2\\pos(540,1700)\\fad(240,120)\\c&H00FFFFFF&}}{_escape_ass(script.cta)}"
        )

    return header + "\n".join(events) + "\n"


def cues_for_scene(cues: list[Cue], scene_id: str, fallback_start: float = 0.0) -> float:
    scene_cues = [cue for cue in cues if cue.scene_id == scene_id]
    if not scene_cues:
        return 4.0
    start = min(cue.start for cue in scene_cues) - 0.11
    end = max(cue.end for cue in scene_cues) + 0.08
    return max(0.8, end - max(fallback_start, start))
