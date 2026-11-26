"""Script data model, JSON I/O, and validation.

The on-disk format is deliberately small and human-editable: a JSON file with
metadata plus an ordered list of scenes.  Everything else (timing, captions,
voice-over, visuals) is derived from it.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ACCENT_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
SUPPORTED_LANGUAGES = ("zh", "en")
SUPPORTED_FORMATS = ("explainer", "story", "promo")


class ScriptError(ValueError):
    """Raised when a script file cannot be parsed or validated."""


@dataclass
class Scene:
    id: str
    text: str
    label: str = ""
    caption: str | None = None
    duration: float | None = None
    accent: str = "#FFD166"
    emphasis: list[str] = field(default_factory=list)

    @property
    def caption_text(self) -> str:
        return (self.caption or self.text).strip()

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if data["caption"] is None:
            data.pop("caption")
        if data["duration"] is None:
            data.pop("duration")
        if not data["label"]:
            data.pop("label")
        if not data["emphasis"]:
            data.pop("emphasis")
        return data


@dataclass
class Script:
    title: str
    topic: str
    scenes: list[Scene]
    language: str = "zh-CN"
    format: str = "explainer"
    hook: str = ""
    cta: str = ""
    hashtags: list[str] = field(default_factory=list)
    schema_version: int = 1

    @property
    def lang(self) -> str:
        return "zh" if self.language.lower().startswith("zh") else "en"

    @property
    def estimated_duration(self) -> float:
        return sum(scene.duration or 4.0 for scene in self.scenes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "title": self.title,
            "topic": self.topic,
            "language": self.language,
            "format": self.format,
            "hook": self.hook,
            "cta": self.cta,
            "hashtags": self.hashtags,
            "scenes": [scene.to_dict() for scene in self.scenes],
        }


def _coerce_scene(raw: Any, index: int) -> Scene:
    if not isinstance(raw, dict):
        raise ScriptError(f"scenes[{index}] must be an object")
    text = str(raw.get("text", "")).strip()
    if not text:
        raise ScriptError(f"scenes[{index}].text is required")
    cap = raw.get("caption")
    duration = raw.get("duration")
    if duration is not None:
        try:
            duration = float(duration)
        except (TypeError, ValueError) as exc:
            raise ScriptError(f"scenes[{index}].duration must be a number") from exc
    accent = str(raw.get("accent", "#FFD166"))
    if not ACCENT_RE.match(accent):
        raise ScriptError(f"scenes[{index}].accent must look like #RRGGBB")
    emphasis = raw.get("emphasis", [])
    if not isinstance(emphasis, list):
        raise ScriptError(f"scenes[{index}].emphasis must be a list")
    return Scene(
        id=str(raw.get("id") or f"s{index + 1}"),
        text=text,
        label=str(raw.get("label", "")),
        caption=str(cap).strip() if cap else None,
        duration=duration,
        accent=accent,
        emphasis=[str(item) for item in emphasis if str(item).strip()],
    )


def load_script(path: str | Path) -> Script:
    path = Path(path)
    if not path.exists():
        raise ScriptError(f"script not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ScriptError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ScriptError("script root must be a JSON object")
    scenes_raw = raw.get("scenes")
    if not isinstance(scenes_raw, list) or not scenes_raw:
        raise ScriptError("script must contain a non-empty 'scenes' list")
    scenes = [_coerce_scene(item, i) for i, item in enumerate(scenes_raw)]
    script = Script(
        title=str(raw.get("title", "")).strip(),
        topic=str(raw.get("topic", "")).strip(),
        scenes=scenes,
        language=str(raw.get("language", "zh-CN")),
        format=str(raw.get("format", "explainer")),
        hook=str(raw.get("hook", "")).strip(),
        cta=str(raw.get("cta", "")).strip(),
        hashtags=[str(tag) for tag in raw.get("hashtags", []) if str(tag).strip()],
        schema_version=int(raw.get("schema_version", 1)),
    )
    errors = validate_script(script)
    if errors:
        raise ScriptError("\n".join(errors))
    return script


def save_script(script: Script, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(script.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def validate_script(script: Script) -> list[str]:
    """Return human-readable validation errors (empty means valid)."""
    errors: list[str] = []
    if not script.title:
        errors.append("title is required")
    if not script.topic:
        errors.append("topic is required")
    if script.lang not in SUPPORTED_LANGUAGES:
        errors.append(f"language must start with one of {SUPPORTED_LANGUAGES}")
    if script.format not in SUPPORTED_FORMATS:
        errors.append(f"format must be one of {SUPPORTED_FORMATS}")
    if not 3 <= len(script.scenes) <= 12:
        errors.append("script must have between 3 and 12 scenes")

    total = 0.0
    seen_ids: set[str] = set()
    for i, scene in enumerate(script.scenes):
        prefix = f"scenes[{i}]"
        if scene.id in seen_ids:
            errors.append(f"{prefix}.id is duplicated: {scene.id}")
        seen_ids.add(scene.id)
        if len(scene.text) > 220:
            errors.append(f"{prefix}.text is too long ({len(scene.text)} > 220 chars)")
        if scene.duration is not None and not 0.8 <= scene.duration <= 20:
            errors.append(f"{prefix}.duration must be between 0.8 and 20 seconds")
        if len(scene.caption_text) > 120:
            errors.append(f"{prefix}.caption is too long ({len(scene.caption_text)} > 120)")
        total += scene.duration or 4.0

    if total < 8:
        errors.append(f"total duration is too short ({total:.1f}s); aim for 15-60s")
    if total > 120:
        errors.append(f"total duration is too long ({total:.1f}s); aim for 15-60s")
    return errors


def summarize(script: Script) -> dict[str, Any]:
    return {
        "title": script.title,
        "format": script.format,
        "language": script.language,
        "scenes": len(script.scenes),
        "estimated_seconds": round(script.estimated_duration, 1),
        "words": sum(len(s.text) for s in script.scenes),
    }
