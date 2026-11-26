# Changelog

## 0.1.0 — 2026-11-26

Initial release.

- Offline-first script → voice → captions → 9:16 MP4 pipeline.
- `new`, `validate`, `score`, `render`, `demo`, `doctor` commands.
- Local TTS adapters: Windows SAPI, macOS `say`, Linux `espeak-ng`; silent fallback.
- Procedural 1080×1920 backgrounds, 80-segment ASS progress bar, keyword emphasis.
- Hook Score with transparent dimensions and editorial suggestions.
- Publishing kit: SRT/ASS, thumbnail, metadata, platform copy, pre-publish checklist.
- Unit tests and an optional FFmpeg render smoke test.
- Demo: 61.8 s explainer rendered at 1080×1920 / 30 fps with Chinese SAPI voice.
