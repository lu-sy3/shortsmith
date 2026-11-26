import unittest

from shortsmith.scoring import score_hook, score_script
from shortsmith.scriptgen import new_script


class ScoringTests(unittest.TestCase):
    def test_specific_hook_beats_vague_hook(self):
        vague = score_hook("这个视频讲一个很重要的事情。")
        strong = score_hook("你花8小时做的AI短剧，观众只看了1.7秒。")
        self.assertGreater(strong.total, vague.total)
        self.assertGreater(strong.dimensions["specificity"], vague.dimensions["specificity"])

    def test_clickbait_is_flagged(self):
        result = score_hook("震惊！100%稳赚的AI短剧方法，必看！")
        self.assertTrue(result.flags)
        self.assertLess(result.total, 100)

    def test_suggestions_are_actionable(self):
        result = score_hook("这个想法不错。")
        self.assertTrue(result.suggestions)
        self.assertTrue(any("number" in suggestion.lower() or "数字" in suggestion for suggestion in result.suggestions))

    def test_script_score_has_expected_keys(self):
        script = new_script("AI短剧", "explainer", "zh")
        result = score_script(script)
        for key in ("total", "hook", "pacing", "caption_clarity", "suggestions", "note"):
            self.assertIn(key, result)


if __name__ == "__main__":
    unittest.main()
