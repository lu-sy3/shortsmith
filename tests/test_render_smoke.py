import json
import os
import tempfile
import unittest
from pathlib import Path

from shortsmith.render import RenderOptions, render_script


@unittest.skipUnless(os.environ.get("SHORTSMITH_RUN_RENDER") == "1", "set SHORTSMITH_RUN_RENDER=1 to run the encoder test")
class RenderSmokeTest(unittest.TestCase):
    def test_silent_render_produces_mp4_and_assets(self):
        script = {
            "title": "Render smoke",
            "topic": "render smoke",
            "language": "en-US",
            "format": "explainer",
            "hook": "A three scene render test.",
            "cta": "Done.",
            "hashtags": ["#test"],
            "scenes": [
                {"id": "a", "label": "HOOK", "text": "First scene.", "caption": "First scene", "duration": 3},
                {"id": "b", "label": "BODY", "text": "Second scene.", "caption": "Second scene", "duration": 3},
                {"id": "c", "label": "CTA", "text": "Third scene.", "caption": "Third scene", "duration": 3},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            script_path = base / "script.json"
            script_path.write_text(json.dumps(script), encoding="utf-8")
            result = render_script(
                script_path,
                RenderOptions(
                    out_dir=base / "out",
                    quality="draft",
                    tts="none",
                    width=360,
                    height=640,
                    fps=8,
                ),
            )
            self.assertTrue(result.video.exists())
            self.assertGreater(result.video.stat().st_size, 10_000)
            self.assertTrue(result.thumbnail.exists())
            self.assertTrue(result.srt.exists())
            self.assertGreater(result.duration, 8)
            metadata = json.loads(result.metadata.read_text(encoding="utf-8"))
            self.assertEqual(metadata["resolution"], "360x640")


if __name__ == "__main__":
    unittest.main()
