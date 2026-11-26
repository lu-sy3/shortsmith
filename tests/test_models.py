import json
import tempfile
import unittest
from pathlib import Path

from shortsmith.models import ScriptError, load_script, save_script, validate_script
from shortsmith.scriptgen import new_script


class ModelTests(unittest.TestCase):
    def test_bundled_demo_is_valid(self):
        path = Path(__file__).resolve().parents[1] / "shortsmith" / "data" / "demo-zh.json"
        script = load_script(path)
        self.assertGreaterEqual(len(script.scenes), 3)
        self.assertEqual(script.lang, "zh")

    def test_roundtrip(self):
        script = new_script("测试主题", "explainer", "zh")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.json"
            save_script(script, path)
            loaded = load_script(path)
            self.assertEqual(loaded.title, script.title)
            self.assertEqual(len(loaded.scenes), len(script.scenes))

    def test_duplicate_scene_id_rejected(self):
        raw = {
            "title": "x",
            "topic": "x",
            "scenes": [
                {"id": "a", "text": "one", "duration": 3},
                {"id": "a", "text": "two", "duration": 3},
                {"id": "c", "text": "three", "duration": 3},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaises(ScriptError):
                load_script(path)

    def test_bad_accent_rejected(self):
        raw = {
            "title": "x",
            "topic": "x",
            "scenes": [
                {"id": "a", "text": "one", "duration": 3, "accent": "red"},
                {"id": "b", "text": "two", "duration": 3},
                {"id": "c", "text": "three", "duration": 3},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaises(ScriptError):
                load_script(path)

    def test_total_duration_guard(self):
        script = new_script("x", "explainer", "en")
        for scene in script.scenes:
            scene.duration = 1.0
        errors = validate_script(script)
        self.assertTrue(any("too short" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
