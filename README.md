# ShortSmith

[![CI](https://github.com/lu-sy3/shortsmith/actions/workflows/ci.yml/badge.svg)](https://github.com/lu-sy3/shortsmith/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/lu-sy3/shortsmith)](https://github.com/lu-sy3/shortsmith/releases)
[![GitHub](https://img.shields.io/badge/GitHub-lu--sy3%2Fshortsmith-181717?logo=github)](https://github.com/lu-sy3/shortsmith)

**离线优先的竖屏短视频工厂：一条命令，把脚本变成 9:16 成片、字幕、封面和发布素材。**

不需要 API Key，不需要云端剪辑，不依赖素材库。Windows 自带中文语音，FFmpeg 由 `imageio-ffmpeg` 自动提供。

![ShortSmith preview](docs/preview.jpg)

[▶ 观看 61 秒 demo](demo/shortsmith-demo.mp4) · 1080×1920 / 30fps / 中文 SAPI 配音 / 无 API Key

> 这是一个生产工具，不是“必然赚钱”的承诺。能不能变现，取决于选题、留存、平台规则和持续运营。

---

## 为什么做这个项目

我研究了 GitHub 上几个已经被验证的方向（截至 2026-11）：

| 项目 | 规模 | 核心做法 | 可复用的经验 |
| --- | --- | --- | --- |
| [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | 140k+ stars | 主题 → 脚本 → 素材 → 字幕 → 成片，带 WebUI 和多模型适配 | 一键工作流 + 免费本地运行 + 清晰的配置面板 |
| [ShortGPT](https://github.com/RayVentura/ShortGPT) | 8k+ stars | 面向 YouTube Shorts / TikTok 的自动化框架 | 把“编辑步骤”拆成可替换的引擎 |
| [Jellyfish](https://github.com/Quriosity-agent/articles/blob/main/2026-03-18/jellyfish-analysis-en.md) | 开源短剧工厂分析 | 剧本 → 分镜 → 角色一致性 → 视频生成 → 后期 | 短剧的难点是角色/场景一致性，不是单次生成 |
| [ai-drama-generator](https://github.com/honolulu0/ai-drama-generator) | 中文短剧平台 | 剧本、角色、分镜、视频合成的一站式生产 | 中文创作者需要“可编辑的中间产物” |
| [faceless-content-cli](https://pypi.org/project/faceless-content-cli/) | 轻量 CLI | Topic → LLM script → Edge-TTS → FFmpeg | CLI 形式更适合批量和自动化 |

共同点：**真正稀缺的不是“生成画面”，而是让人看完前三秒。** 大多数项目把注意力放在模型和素材上，脚本、钩子、节奏、字幕安全区反而靠人。

ShortSmith 的选择：

- **窄**：只做 15–90 秒的竖屏口播/解说/推广/微短剧，不做全功能 WebUI。
- **离线**：默认使用本机 TTS + 程序化画面，零 API Key 也能出片。
- **可编辑**：脚本是普通 JSON，所有中间产物（SRT / ASS / 封面 / 元数据）都保留。
- **可解释**：内置 Hook Score，告诉你开头为什么弱，而不是只给一个黑盒分数。
- **可发布**：直接生成标题、描述、话题标签、平台检查清单。

---

## 快速开始

### Windows

```powershell
git clone https://github.com/lu-sy3/shortsmith.git
cd shortsmith
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
shortsmith doctor
shortsmith demo --out out\demo --quality draft
```

### macOS / Linux

```bash
git clone https://github.com/lu-sy3/shortsmith.git
cd shortsmith
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
shortsmith doctor
shortsmith demo --out out/demo --quality draft
```

`doctor` 会检查 FFmpeg、libass、字体和 TTS。首次运行如果缺少 FFmpeg，`imageio-ffmpeg` 会自动下载一个带 libass 的构建。

### 输出

```text
out/demo/
├── video.mp4          # 9:16 成片，H.264 + AAC
├── thumbnail.jpg      # 1080x1920 封面
├── captions.srt       # 可上传的字幕
├── captions.ass       # 带样式/进度条的字幕工程
├── metadata.json      # 时长、分辨率、Hook Score、平台文案
├── caption.txt        # 纯文本发布文案
└── publish.md         # 发布前检查清单
```

---

## 命令

```bash
# 1. 从主题生成可编辑脚本（explainer / story / promo）
shortsmith new --topic "为什么你做的AI短剧没人看" --template explainer --out projects/ai-drama.json

# 2. 检查结构与时长
shortsmith validate projects/ai-drama.json

# 3. 给钩子和节奏打分
shortsmith score projects/ai-drama.json

# 4. 出片
shortsmith render projects/ai-drama.json --out out/ai-drama --quality draft

# 5. 正式发布版（1080x1920 / 30fps）
shortsmith render projects/ai-drama.json --out out/ai-drama-final --quality final
```

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--quality draft/final` | draft = 720x1280@24，final = 1080x1920@30 |
| `--tts auto/none/windows/macos/espeak` | 默认自动选择本机语音 |
| `--voice "Microsoft Huihui Desktop"` | 指定系统语音 |
| `--rate -10..10` | 语速 |
| `--seed 7` | 程序化画面种子，保证可复现 |
| `--keep-work` | 保留中间帧和音频，便于排查 |
| `--dry-run` | 只规划时间线，不编码 |

---

## 脚本格式

```json
{
  "title": "为什么你做的AI短剧没人看？",
  "topic": "AI短剧没人看",
  "language": "zh-CN",
  "format": "explainer",
  "hook": "你花8小时做的AI短剧，观众只看了1.7秒。",
  "cta": "把你现在的开头发在评论区。",
  "hashtags": ["#AI短剧", "#短视频运营"],
  "scenes": [
    {
      "id": "s1",
      "label": "HOOK",
      "text": "你花8小时做的AI短剧，观众只看了1.7秒。",
      "caption": "8小时做的AI短剧\n观众只看了1.7秒",
      "duration": 6.2,
      "accent": "#FFD166",
      "emphasis": ["1.7秒"]
    }
  ]
}
```

- `text` 是配音文本，`caption` 是屏幕字幕（可换行、可用 `**重点**`）。
- `duration` 是最短时长；启用 TTS 时会自动扩展到“语音 + 留白”。
- `emphasis` 里的词会用该场景的 `accent` 颜色高亮。
- `format` 支持 `explainer`、`story`、`promo`，`shortsmith new` 会给出不同的六段式骨架。

---

## 工作流

```text
JSON script
   │
   ├─ validate / hook score
   ├─ local TTS (SAPI / say / espeak) ──► per-scene WAV
   ├─ timeline + caption chunking ──────► SRT + ASS
   ├─ procedural backgrounds (Pillow) ──► 9:16 stills
   ├─ FFmpeg zoompan + concat ──────────► silent master
   └─ FFmpeg mux + libass + loudnorm ───► video.mp4
                                             ├─ thumbnail.jpg
                                             ├─ metadata.json
                                             └─ publish.md
```

设计约束：

- 字幕始终按 1080×1920 排版，libass 自动缩放到 draft/final 分辨率，避免“draft 字幕飞出画面”。
- 音频先合成，视频按音频时长切片，字幕与语音共享同一条时间线。
- 合成音频统一为 44.1kHz / 16-bit / mono，最终 `loudnorm` 到 -16 LUFS。
- 画面全部程序化生成，没有版权素材；音乐需要你自己提供并确认授权。

---

## Hook Score 怎么算

`shortsmith score` 用可解释的编辑规则打分（不是平台预测）：

| 维度 | 看什么 |
| --- | --- |
| curiosity | 是否有反常识、悬念、认知缺口 |
| specificity | 是否有具体数字、时间、成本 |
| stakes | 是否指出“不看的代价” |
| clarity | 是否能在一次呼吸内说完 |
| honesty | 是否出现“稳赚 / 必看 / 100%”等高风险词 |
| length | 12–45 个中文字符为佳 |

它只能帮你排除明显弱开头，**不能保证流量**。真正的验证仍然是发布后的 3 秒留存和完播率。

---

## 它不做什么

- 不生成真人面部、不接 API 生图/生视频、不做唇形同步。
- 不自动上传到抖音/TikTok/YouTube（平台登录与风控不适合脚本硬编码）。
- 不提供音乐库；请使用已授权音乐。
- 不承诺收益，不提供“搬运/洗稿”能力。

## 路线图

- [ ] 可选 OpenAI-compatible LLM 脚本适配器
- [ ] Edge-TTS / Azure TTS 适配器（更自然的中文）
- [ ] 背景音乐 ducking 与自动节拍卡点
- [ ] 批量渲染队列与 CSV 选题表
- [ ] 字幕安全区预设（TikTok / Shorts / 视频号）
- [ ] 多语言字幕与配音

---

## 开发与测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖脚本校验、Hook 评分、字幕分块、SRT/ASS 生成和模板。渲染链路需要 FFmpeg + 字体，建议先跑：

```bash
shortsmith doctor
shortsmith demo --out out/demo --quality draft
```

## 研究、变现与发布文档

- [研究笔记：GitHub 上的短剧/短视频项目](docs/RESEARCH.md)
- [变现路径与单位经济](docs/MONETIZATION.md)
- [发布到 GitHub 与内容平台](docs/PUBLISHING.md)

## License

MIT. 见 [LICENSE](LICENSE)。

---

## English summary

ShortSmith is an offline-first CLI that turns a small JSON script into a vertical 9:16 video with local TTS, styled captions, procedural visuals, a thumbnail, and a publishing kit. It is deliberately narrow: 15–90 second faceless explainers, promos, and micro-dramas. No API key is required; Windows SAPI, macOS `say`, and Linux `espeak-ng` are supported. Hook scoring is transparent and editorial, not a promise of reach or revenue.
