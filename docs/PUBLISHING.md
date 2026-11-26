# 发布指南

## 1. 发布到 GitHub

### 准备

```bash
git init
git add .
git commit -m "feat: initial ShortSmith release"
```

### 方式 A：GitHub CLI（推荐）

```bash
gh auth login
gh repo create shortsmith --public --source=. --remote=origin --push
```

### 方式 B：网页 + git remote

1. 在 GitHub 新建空仓库 `shortsmith`（不要勾选 README / .gitignore / license）。
2. 执行：

```bash
git branch -M main
git remote add origin https://github.com/<your-name>/shortsmith.git
git push -u origin main
```

### 发布 Release

```bash
git tag v0.1.0
git push origin v0.1.0
gh release create v0.1.0 \
  --title "ShortSmith v0.1.0" \
  --notes "Offline-first vertical video factory. Demo included."
```

可以把 `demo/shortsmith-demo.mp4` 和 `demo/thumbnail.jpg` 作为 release asset 上传，避免仓库体积过大。

## 2. 发布前检查

- [ ] `python -m unittest discover -s tests -v` 全绿。
- [ ] `shortsmith doctor` 通过。
- [ ] `shortsmith demo` 能出片，画面/字幕/音频正常。
- [ ] README 的截图、命令、路径与实际一致。
- [ ] 没有提交 `out/`、`.venv/`、API Key、个人路径。
- [ ] LICENSE、`.gitignore`、CI 已包含。
- [ ] demo 视频不含未授权音乐/字体/肖像。

## 3. 发布到内容平台

### YouTube Shorts

- 9:16，建议 1080×1920；时长 ≤ 3 分钟。
- 标题前 40 个字符放钩子；描述第一行重复钩子。
- 添加 `#Shorts` 和 2–3 个垂直标签。
- 使用平台提供的 altered/synthetic content 标识（如适用）。

### TikTok

- 9:16，前 3 秒决定大部分留存。
- 字幕不要压到底部 UI；本项目字幕底部在 1512/1920，已留出空间。
- 对 realistic AI 内容使用平台 AI 生成标签。
- 不要用未授权音乐；平台曲库内的音乐才安全。

### 抖音 / 视频号

- 1080×1920，封面文字要大、少、对比强。
- 按平台要求进行 AIGC 标识。
- 避免绝对化广告用语；金融/医疗/法律内容需资质。

## 4. 发布文案模板

```text
标题：为什么你做的AI短剧没人看？

正文：
你花8小时做的AI短剧，观众只看了1.7秒。
不是画面不够好，是第一句话就错了。

把开头改成：具体结果 + 反常识 + 代价。
先测三版，再决定要不要放量。

#AI短剧 #短视频运营 #内容创作 #完播率
```

## 5. 后续迭代

- 用真实留存数据反推 Hook Score 权重，而不是拍脑袋。
- 收集 20 条评论，提炼下一个选题。
- 每月回顾一次平台规则（AI 标识、音乐授权、广告法）。
- 把重复的选题/模板沉淀到 `projects/`，但不要把客户隐私提交到仓库。
