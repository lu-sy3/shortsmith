"""Offline script scaffolds based on proven short-form structures.

The scaffolds are starting points, not finished creative work.  Edit the JSON,
then let the renderer handle timing, voice-over, captions, and layout.
"""

from __future__ import annotations

import re

from .models import Scene, Script

ACCENTS = ("#FFD166", "#7BD389", "#7CC6FE", "#FF8FA3", "#C9A7FF", "#FFB86B")


def _clean_topic(topic: str) -> str:
    return re.sub(r"\s+", " ", topic).strip().rstrip("。.!！?？")


def _scene(index: int, label: str, text: str, caption: str, accent: str) -> Scene:
    return Scene(
        id=f"s{index + 1}",
        label=label,
        text=text,
        caption=caption,
        accent=accent,
    )


def _explainer(topic: str, lang: str) -> list[Scene]:
    if lang == "zh":
        rows = [
            ("HOOK", f"关于{topic}，大多数人第一步就做反了。", f"关于{topic}\n第一步就做反了"),
            ("PROBLEM", "先别急着加量。你要解决的不是做多少，而是凭什么让人停下来。", "不是做多少\n而是凭什么让人停下"),
            ("INSIGHT", "观众划走，不是不感兴趣，是前三秒没看到继续看下去的理由。", "划走不是因为不感兴趣\n是前三秒没给理由"),
            ("METHOD", "把开头改成：具体结果，加反常识，再加代价。三秒内说清“跟我有关”。", "具体结果 + 反常识 + 代价\n三秒说清“跟我有关”"),
            ("PROOF", "同样的内容，只换开头，完播率可能差出一截。先做三版测试，再决定放量。", "只换开头\n完播率可能差一截"),
            ("CTA", "把你现在的开头发在评论区，我帮你改成三秒钩子。", "开头发评论区\n我帮你改成三秒钩子"),
        ]
    else:
        rows = [
            ("HOOK", f"Most people get {topic} backwards on the very first step.", f"Most people get\n{topic} backwards"),
            ("PROBLEM", "The problem is not volume. It is whether the first three seconds give anyone a reason to stay.", "It is not volume\nIt is the first 3 seconds"),
            ("INSIGHT", "Viewers do not scroll because they are uninterested. They scroll because the opening gives them nothing to want.", "They scroll because\nthe opening gives them nothing"),
            ("METHOD", "Use a three-part hook: concrete result, counterintuitive claim, and the cost of ignoring it.", "Result + counterintuitive claim\n+ the cost of ignoring it"),
            ("PROOF", "Same footage, new opening, very different retention. Test three hooks before you scale.", "Same footage, new opening\nTest 3 hooks first"),
            ("CTA", "Drop your current opening in the comments and I will rewrite it as a three-second hook.", "Drop your opening\nI will rewrite it"),
        ]
    return [_scene(i, label, text, caption, ACCENTS[i % len(ACCENTS)]) for i, (label, text, caption) in enumerate(rows)]


def _story(topic: str, lang: str) -> list[Scene]:
    if lang == "zh":
        rows = [
            ("SETUP", f"{topic}。所有人都以为，这件事会按计划走下去。", f"{topic}\n所有人都以为会顺利"),
            ("INCITING", "直到那天，主角收到一条不该出现的消息。", "直到那天\n收到一条不该出现的消息"),
            ("ESCALATION", "他开始查，却发现每个线索，都指向同一个被删掉的夜晚。", "每条线索\n都指向被删掉的夜晚"),
            ("TWIST", "最信任的人，才是最早知道真相的人。", "最信任的人\n最早知道真相"),
            ("CLIMAX", "门打开的那一刻，他终于明白：这不是意外，是一场提前写好的局。", "这不是意外\n是提前写好的局"),
            ("CLIFFHANGER", "可真正操盘的人，还在镜头外。下一集，反转继续。", "真正操盘的人\n还在镜头外"),
        ]
    else:
        rows = [
            ("SETUP", f"{topic}. Everyone believes the plan is under control.", f"{topic}\nEveryone believes it is fine"),
            ("INCITING", "Then a message arrives that should not exist.", "Then a message arrives\nthat should not exist"),
            ("ESCALATION", "Every clue points to the same deleted night.", "Every clue points to\nthe same deleted night"),
            ("TWIST", "The person they trust most knew the truth first.", "The person they trust most\nknew first"),
            ("CLIMAX", "The door opens. It was never an accident. It was a plan written in advance.", "Not an accident\nA plan written in advance"),
            ("CLIFFHANGER", "The person really running it is still off camera. Next episode, the turn continues.", "The real operator\nis still off camera"),
        ]
    return [_scene(i, label, text, caption, ACCENTS[i % len(ACCENTS)]) for i, (label, text, caption) in enumerate(rows)]


def _promo(topic: str, lang: str) -> list[Scene]:
    if lang == "zh":
        rows = [
            ("HOOK", f"如果你的{topic}还在靠熬夜硬撑，这条一定要看完。", "还在靠熬夜硬撑？\n这条看完"),
            ("PROBLEM", "你缺的不是努力，是一套能重复的流程。", "缺的不是努力\n是能重复的流程"),
            ("SOLUTION", "ShortSmith 把脚本、配音、字幕、画面，合成一条命令。", "脚本 + 配音 + 字幕 + 画面\n一条命令"),
            ("PROOF", "离线运行，免费，输出 1080×1920 成片和发布素材。", "离线、免费\n1080×1920 成片"),
            ("OFFER", "今天先跑一条 30 秒样品，再决定要不要继续。", "先跑一条 30 秒样品\n再决定"),
            ("CTA", "项目开源，链接在主页。先收藏，今晚就能用。", "开源项目\n今晚就能用"),
        ]
    else:
        rows = [
            ("HOOK", f"If your {topic} still depends on all-nighters, watch this.", "Still depends on\nall-nighters?"),
            ("PROBLEM", "You do not need more effort. You need a repeatable process.", "Not more effort\nA repeatable process"),
            ("SOLUTION", "ShortSmith turns script, voice, captions, and visuals into one command.", "Script + voice + captions\n+ visuals = one command"),
            ("PROOF", "Runs offline, free, and exports a 1080x1920 master plus publishing assets.", "Offline, free\n1080x1920 master"),
            ("OFFER", "Run one 30-second sample today, then decide whether to scale.", "Run one sample today\nthen decide"),
            ("CTA", "The project is open source. Link in bio. Save it and use it tonight.", "Open source\nUse it tonight"),
        ]
    return [_scene(i, label, text, caption, ACCENTS[i % len(ACCENTS)]) for i, (label, text, caption) in enumerate(rows)]


def new_script(topic: str, template: str = "explainer", lang: str = "zh") -> Script:
    topic = _clean_topic(topic)
    if not topic:
        raise ValueError("topic must not be empty")
    lang = "zh" if lang.lower().startswith("zh") else "en"
    template = template.lower()
    builders = {"explainer": _explainer, "story": _story, "promo": _promo}
    if template not in builders:
        raise ValueError(f"template must be one of {sorted(builders)}")
    scenes = builders[template](topic, lang)
    hashtags = (
        ["#AI短剧", "#短视频运营", "#内容创作", "#AI工具"]
        if lang == "zh"
        else ["#AIVideo", "#ShortForm", "#ContentStrategy", "#AITools"]
    )
    tag = re.sub(r"[^\w\u3400-\u9fff]+", "", topic)[:16]
    if tag:
        hashtags.insert(0, f"#{tag}")
    return Script(
        title=topic if len(topic) <= 28 else topic[:28],
        topic=topic,
        scenes=scenes,
        language="zh-CN" if lang == "zh" else "en-US",
        format=template,
        hook=scenes[0].text,
        cta=scenes[-1].text,
        hashtags=hashtags,
    )
