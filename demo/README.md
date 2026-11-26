# ShortSmith demo

| | |
| --- | --- |
| File | `shortsmith-demo.mp4` |
| Duration | 61.8 s |
| Resolution | 1080 × 1920 (9:16) |
| Frame rate | 30 fps |
| Video | H.264 High, yuv420p |
| Audio | AAC LC, 48 kHz, mono |
| Voice | Microsoft Huihui Desktop (Windows SAPI, zh-CN) |
| Music | None |
| Script | `shortsmith/data/demo-zh.json` |
| Render command | `shortsmith demo --out out/demo --quality final` |

The demo is an explainer about why AI short dramas lose viewers in the first
three seconds. It is intentionally meta: the same pipeline is used to make a
video about making short videos.

## What is generated

- Backgrounds: Pillow gradients, grain, rings, scene numbers.
- Motion: FFmpeg `zoompan` per scene.
- Captions: ASS with per-scene kicker, 80-segment progress bar, keyword color.
- Voice: local SAPI, one WAV per scene, concatenated to an exact timeline.
- Thumbnail: 1080×1920, title + hook + Hook Score.

## Recreate

```bash
shortsmith demo --out out/demo --quality final
```

No API key, no stock footage, no music. If you republish the demo, add your own
channel branding and check the platform's synthetic-media disclosure rules.
