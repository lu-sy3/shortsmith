# 研究笔记：GitHub 上的短剧与短视频自动化项目

调研时间：2026-11-26。以下数据来自 GitHub API、项目 README 和公开分析文章。星标数是当时快照，会持续变化。

## 1. MoneyPrinterTurbo

- 仓库：<https://github.com/harry0703/MoneyPrinterTurbo>
- 规模：约 145k stars、23k forks（2026-11）
- 许可：MIT
- 描述：输入主题或关键词，自动生成视频脚本、匹配素材、生成字幕和背景音乐，合成高清短视频。

值得学习的地方：

1. **一键工作流**：把 LLM、素材检索、TTS、字幕、FFmpeg 串成一个可理解的流水线。
2. **多供应商适配**：LLM、TTS、素材源都可以切换，避免绑定单一云服务。
3. **WebUI + API + CLI**：不同用户有不同入口；但核心仍然是同一条渲染管线。
4. **本地优先**：提供桌面包、Docker、Colab，降低非技术用户的门槛。

它没有解决的问题（也是本项目的切入点）：

- 素材匹配依赖外部素材源，版权和可用性不可控。
- 没有把“开头钩子”作为一等公民；脚本质量仍然靠调用者。
- 功能面很宽，二次开发和自动化集成成本高。

## 2. ShortGPT

- 仓库：<https://github.com/RayVentura/ShortGPT>
- 规模：约 8.2k stars、1.2k forks（2026-11）
- 许可：MIT
- 描述：面向 YouTube Shorts / TikTok 频道自动化的实验性框架。

值得学习的地方：

- 把“编辑步骤”抽象成可替换的 engine（脚本、素材、配音、剪辑）。
- 强调从内容到成片的完整链路，而不是单点生成。
- 对频道自动化的流程建模很清晰。

局限：

- 依赖多个外部模型/素材服务，成本和可复现性受环境影响。
- 项目更新节奏和依赖维护是长期成本。

## 3. Jellyfish / AI 短剧工厂分析

- 文章：<https://github.com/Quriosity-agent/articles/blob/main/2026-03-18/jellyfish-analysis-en.md>
- 主题：从剧本到成片的一站式 AI 短剧生产。

文章里最有价值的一点：短剧的护城河不是“能生成一个镜头”，而是：

- 剧本结构；
- 分镜；
- 角色/场景/道具的一致性；
- 后期节奏；
- 一键导出。

这解释了为什么“AI 短剧”看起来门槛低，实际交付质量差异巨大。对独立开发者的启示是：**不要同时做模型、角色一致性和剪辑平台，先做一个能被验证的窄环节。**

## 4. ai-drama-generator

- 仓库：<https://github.com/honolulu0/ai-drama-generator>
- 描述：AI 驱动的短剧创作平台，支持剧本、角色、分镜和视频合成，支持 OpenAI、Gemini、Claude、DeepSeek 等模型。

值得学习的地方：

- 中文创作者需要“可编辑的中间产物”（剧本、角色设定、分镜），而不是一次性黑盒视频。
- 多模型适配是现实需求，但会显著增加配置复杂度。

## 5. faceless-content-cli

- 包：<https://pypi.org/project/faceless-content-cli/>
- 描述：Topic → LLM script → Edge-TTS voiceover → FFmpeg video，面向 faceless 内容。

值得学习的地方：

- CLI 比 WebUI 更适合批量和自动化。
- 用 Edge-TTS 解决中文音质问题，用 FFmpeg 解决合成问题。
- 依赖 Ollama 本地 LLM，进一步降低 API 成本。

局限：需要 FFmpeg、Ollama 和 Edge-TTS 网络服务；对“无网络、零依赖”场景不够友好。

## 6. 安全扫描方向（作为对照）

- Vigil：<https://pypi.org/project/vigil-scanner/0.1.2/>，静态分析（Semgrep）+ LLM 验证，目标是降低误报。
- Argus：<https://pypi.org/project/armature-argus/>，面向仓库的 agentic 安全扫描工作流。

这两个项目的共同点是“工具 + 判断”：扫描器产生候选，LLM/规则做验证。它们能收费的前提是**可信度和集成深度**，而不是“又一个扫描器”。

安全扫描的变现路径通常是：CI 集成、团队订阅、合规报告、修复服务。它比短视频更 B2B，但信任门槛更高、销售周期更长。作为个人项目，短期现金流不如内容工具直接。

## 7. 结论：为什么选“窄而深”的短视频管线

综合以上项目，我做了三个取舍：

1. **不做全功能平台**：WebUI、素材库、模型市场都会稀释维护能力。ShortSmith 只做 CLI + JSON。
2. **不做“生成越多越好”**：默认离线 TTS + 程序化画面，保证没有 API Key 也能出片；把模型能力留给可选扩展。
3. **把“留存”前置**：脚本结构、Hook Score、字幕节奏、安全区、发布检查清单，都是一等公民。

这不是因为短视频最容易，而是因为它有**可验证的交付物**：一条能播放的 MP4 和一组发布素材。先证明能稳定交付，再谈变现。

## 参考链接

- MoneyPrinterTurbo: <https://github.com/harry0703/MoneyPrinterTurbo>
- ShortGPT: <https://github.com/RayVentura/ShortGPT>
- Jellyfish 分析: <https://github.com/Quriosity-agent/articles/blob/main/2026-03-18/jellyfish-analysis-en.md>
- ai-drama-generator: <https://github.com/honolulu0/ai-drama-generator>
- faceless-content-cli: <https://pypi.org/project/faceless-content-cli/>
- Vigil: <https://pypi.org/project/vigil-scanner/0.1.2/>
- Argus: <https://pypi.org/project/armature-argus/>
- huobao-drama: <https://github.com/chatfire-AI/huobao-drama>
