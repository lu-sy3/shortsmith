import unittest

from shortsmith.models import validate_script
from shortsmith.scriptgen import new_script


class ScriptGenTests(unittest.TestCase):
    def test_all_templates_are_valid(self):
        for template in ("explainer", "story", "promo"):
            script = new_script("AI短剧没人看", template, "zh")
            self.assertEqual(script.format, template)
            self.assertEqual(len(script.scenes), 6)
            self.assertEqual(validate_script(script), [])

    def test_english_template(self):
        script = new_script("faceless video", "explainer", "en")
        self.assertEqual(script.lang, "en")
        self.assertIn("Most people", script.scenes[0].text)

    def test_hashtags_are_populated(self):
        script = new_script("AI短剧", "explainer", "zh")
        self.assertTrue(script.hashtags)
        self.assertTrue(script.hashtags[0].startswith("#"))


if __name__ == "__main__":
    unittest.main()
