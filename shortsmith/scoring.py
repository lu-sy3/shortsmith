"""Explainable heuristics for hook strength and short-video pacing.

These are *editorial* heuristics, not a prediction of platform performance.
They are intentionally transparent so creators can see why a score moves.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .models import Script

CURIOSITY = (
    "为什么", "没人", "秘密", "真相", "竟然", "反而", "反常识", "别再", "错了",
    "误区", "没想到", "关键", "其实", "答案", "被低估", "底层", "第一",
    "why", "nobody", "secret", "truth", "mistake", "wrong", "counterintuitive",
    "actually", "nobody tells", "the real",
)
STAKES = (
    "没人看", "白做", "亏", "限流", "封号", "错过", "失败", "浪费", "掉粉",
    "完播率", "留存", "转化", "收入", "流量", "代价", "风险",
    "lost", "waste", "banned", "demonetized", "churn", "retention", "revenue",
    "risk", "cost",
)
CONTRAST = ("不是", "而是", "但", "却", "反而", "只", "才", "not", "but", "instead", "only")
SECOND_PERSON = ("你", "你的", "you", "your", "you're")
CLICKBAIT = ("震惊", "必看", "100%", " guaranteed", "立刻发财", "稳赚", "包火", "暴涨")


@dataclass
class HookScore:
    total: int
    dimensions: dict[str, int]
    suggestions: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "dimensions": self.dimensions,
            "suggestions": self.suggestions,
            "flags": self.flags,
        }


def _count_any(text: str, terms: tuple[str, ...]) -> int:
    lowered = text.lower()
    return sum(1 for term in terms if term.lower() in lowered)


def _clip(value: float, low: int = 0, high: int = 100) -> int:
    return int(max(low, min(high, round(value))))


def score_hook(text: str) -> HookScore:
    text = (text or "").strip()
    compact = re.sub(r"\s+", "", text)
    length = len(compact)
    numbers = re.findall(r"\d+(?:\.\d+)?\s*(?:%|秒|分钟|天|年|万|亿|w|k|s)?", text, re.IGNORECASE)
    curiosity = _count_any(text, CURIOSITY)
    stakes = _count_any(text, STAKES)
    contrast = _count_any(text, CONTRAST)
    second = _count_any(text, SECOND_PERSON)
    flag_hits = [term for term in CLICKBAIT if term.lower() in text.lower()]

    # Length: 12-45 visible chars is the sweet spot for a spoken hook.
    if 12 <= length <= 45:
        length_score = 100
    elif length < 12:
        length_score = max(20, 100 - (12 - length) * 7)
    else:
        length_score = max(20, 100 - (length - 45) * 3)

    specificity = min(100, 30 + 22 * len(numbers))
    if re.search(r"\d", text):
        specificity += 10
    curiosity_score = min(100, 28 + 24 * curiosity + 10 * contrast)
    stakes_score = min(100, 25 + 25 * stakes + 12 * second)
    clarity = 100 if length <= 55 else max(35, 100 - (length - 55) * 3)
    honesty = 100 - 25 * len(flag_hits)

    dimensions = {
        "curiosity": _clip(curiosity_score),
        "specificity": _clip(specificity),
        "stakes": _clip(stakes_score),
        "clarity": _clip(clarity),
        "honesty": _clip(honesty),
        "length": _clip(length_score),
    }
    total = _clip(
        dimensions["curiosity"] * 0.28
        + dimensions["specificity"] * 0.2
        + dimensions["stakes"] * 0.2
        + dimensions["clarity"] * 0.14
        + dimensions["honesty"] * 0.1
        + dimensions["length"] * 0.08
    )

    suggestions: list[str] = []
    if not numbers:
        suggestions.append("Add one concrete number (time, percentage, or count) to make the claim testable.")
    if not stakes:
        suggestions.append("Name the cost of ignoring the idea: lost views, wasted hours, or missed revenue.")
    if not second:
        suggestions.append("Address the viewer directly with '你' / 'you' so the hook feels personal.")
    if curiosity < 55:
        suggestions.append("Open a curiosity gap: contrast the common belief with what actually happens.")
    if length > 55:
        suggestions.append("Cut the hook to one breath (roughly 12-45 Chinese characters).")
    if flag_hits:
        suggestions.append(f"Remove guaranteed-income / clickbait wording: {', '.join(flag_hits)}.")
    if not suggestions:
        suggestions.append("Hook is tight. Test it against two alternate openings before publishing.")

    return HookScore(total=total, dimensions=dimensions, suggestions=suggestions, flags=flag_hits)


def score_script(script: Script) -> dict[str, Any]:
    hook_text = script.hook or script.scenes[0].text
    hook = score_hook(hook_text)

    durations = [scene.duration or 4.0 for scene in script.scenes]
    avg = sum(durations) / len(durations)
    pacing = 100
    suggestions: list[str] = []
    if avg > 7:
        pacing -= 25
        suggestions.append("Average scene is longer than 7s; cut dead air or split the scene.")
    if avg < 2.2:
        pacing -= 20
        suggestions.append("Scenes are very short; give each idea enough room to land.")
    if max(durations) > 10:
        pacing -= 15
        suggestions.append("One scene runs over 10s; add a visual or caption change to reset attention.")

    # Caption density: 2-4 chunks per scene keeps the screen moving.
    caption_penalty = 0
    for scene in script.scenes:
        cap = scene.caption_text
        if len(cap) > 40:
            caption_penalty += 8
    clarity = max(30, 100 - caption_penalty)
    if caption_penalty:
        suggestions.append("Shorten captions: one idea per caption card, ideally under 40 characters.")

    total = _clip(hook.total * 0.6 + pacing * 0.2 + clarity * 0.2)
    return {
        "total": total,
        "hook": hook.to_dict(),
        "pacing": _clip(pacing),
        "caption_clarity": clarity,
        "suggestions": suggestions,
        "note": "Editorial heuristic only; validate with real retention data.",
    }
