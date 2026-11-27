"""Command-line interface for ShortSmith."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from . import __version__
from .doctor import print_doctor, run_doctor
from .models import ScriptError, load_script, save_script, summarize
from .render import RenderError, RenderOptions, render_script
from .scoring import score_script
from .scriptgen import new_script


def _utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


def _slug(text: str) -> str:
    ascii_slug = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if ascii_slug:
        return ascii_slug[:48]
    return "short-" + re.sub(r"\W+", "", text)[:20] if re.sub(r"\W+", "", text) else "short"


def cmd_new(args: argparse.Namespace) -> int:
    script = new_script(args.topic, args.template, args.lang)
    out = Path(args.out) if args.out else Path("projects") / f"{_slug(args.topic)}.json"
    save_script(script, out)
    print(f"Created {out}")
    print(f"  {len(script.scenes)} scenes, ~{script.estimated_duration:.0f}s, template={script.format}")
    print(f"Next: shortsmith render {out} --out out/{out.stem} --quality draft")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    script = load_script(args.script)
    info = summarize(script)
    print("VALID")
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    script = load_script(args.script)
    result = score_script(script)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(f"Hook score: {result['total']}/100")
    print(f"  hook           {result['hook']['total']}/100")
    print(f"  pacing         {result['pacing']}/100")
    print(f"  caption clarity {result['caption_clarity']}/100")
    print("\nDimensions:")
    for name, value in result["hook"]["dimensions"].items():
        print(f"  {name:12s} {value:3d}")
    suggestions = result["suggestions"] + result["hook"]["suggestions"]
    if suggestions:
        print("\nSuggestions:")
        for suggestion in suggestions:
            print(f"  - {suggestion}")
    print(f"\n{result['note']}")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    script_path = Path(args.script)
    out = Path(args.out) if args.out else Path("out") / script_path.stem
    options = RenderOptions(
        out_dir=out,
        quality=args.quality,
        tts=args.tts,
        voice=args.voice,
        rate=args.rate,
        seed=args.seed,
        keep_work=args.keep_work,
        width=args.width,
        height=args.height,
        fps=args.fps,
        dry_run=args.dry_run,
    )
    result = render_script(script_path, options)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    if result.warnings:
        print("\nWarnings:", file=sys.stderr)
        for warning in result.warnings:
            print(f"  - {warning}", file=sys.stderr)
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    demo = Path(__file__).resolve().parent / "data" / "demo-zh.json"
    if not demo.exists():
        demo = Path(__file__).resolve().parent.parent / "examples" / "demo-zh.json"
    if not demo.exists():
        raise ScriptError("Bundled demo script is missing; run `shortsmith new` instead.")
    out = Path(args.out) if args.out else Path("out") / "demo-zh"
    options = RenderOptions(
        out_dir=out,
        quality=args.quality,
        tts=args.tts,
        voice=args.voice,
        seed=7,
        keep_work=args.keep_work,
    )
    result = render_script(demo, options)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    info = run_doctor()
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print_doctor(info)
    return 0 if info["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shortsmith",
        description="Offline-first AI short-video factory: script -> voice -> captions -> 9:16 MP4.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_new = sub.add_parser("new", help="scaffold a script from a topic")
    p_new.add_argument("--topic", required=True, help="video topic or premise")
    p_new.add_argument("--template", choices=("explainer", "story", "promo"), default="explainer")
    p_new.add_argument("--lang", choices=("zh", "en"), default="zh")
    p_new.add_argument("--out", help="output JSON path")
    p_new.set_defaults(func=cmd_new)

    p_validate = sub.add_parser("validate", help="validate a script file")
    p_validate.add_argument("script")
    p_validate.set_defaults(func=cmd_validate)

    p_score = sub.add_parser("score", help="score hook and pacing")
    p_score.add_argument("script")
    p_score.add_argument("--json", action="store_true")
    p_score.set_defaults(func=cmd_score)

    p_render = sub.add_parser("render", help="render MP4 + captions + thumbnail")
    p_render.add_argument("script")
    p_render.add_argument("--out", help="output directory (default: out/<script-name>)")
    p_render.add_argument("--quality", choices=("draft", "final"), default="draft")
    p_render.add_argument("--tts", default="auto", help="auto, none, windows, edge, macos, espeak")
    p_render.add_argument("--voice", default="auto", help="voice name or 'auto'")
    p_render.add_argument("--rate", type=int, default=0, help="TTS rate, -10..10")
    p_render.add_argument("--seed", type=int, default=7, help="deterministic visual seed")
    p_render.add_argument("--width", type=int)
    p_render.add_argument("--height", type=int)
    p_render.add_argument("--fps", type=int)
    p_render.add_argument("--keep-work", action="store_true", help="keep intermediate files")
    p_render.add_argument("--dry-run", action="store_true", help="plan only; no encode")
    p_render.set_defaults(func=cmd_render)

    p_demo = sub.add_parser("demo", help="render the bundled Chinese demo")
    p_demo.add_argument("--out", help="output directory")
    p_demo.add_argument("--quality", choices=("draft", "final"), default="draft")
    p_demo.add_argument("--tts", default="auto")
    p_demo.add_argument("--voice", default="auto")
    p_demo.add_argument("--keep-work", action="store_true")
    p_demo.set_defaults(func=cmd_demo)

    p_doctor = sub.add_parser("doctor", help="check ffmpeg, fonts, and TTS")
    p_doctor.add_argument("--json", action="store_true")
    p_doctor.set_defaults(func=cmd_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ScriptError, RenderError, ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
