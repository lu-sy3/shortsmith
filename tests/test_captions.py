import unittest
from pathlib import Path

from shortsmith.captions import build_cues, split_caption, to_ass, to_srt
from shortsmith.models import load_script


class CaptionTests(unittest.TestCase):
    def test_split_keeps_chunks_short(self):
        chunks = split_caption("这是一个很长的中文句子，用来测试字幕到底会不会被正确拆分。", "zh", max_units=8)
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 12)

    def test_explicit_line_breaks_are_respected(self):
        chunks = split_caption("第一行\n第二行", "zh", max_units=20)
        self.assertEqual(chunks, ["第一行", "第二行"])

    def test_cues_stay_inside_timeline(self):
        path = Path(__file__).resolve().parents[1] / "shortsmith" / "data" / "demo-zh.json"
        script = load_script(path)
        durations = [4.0] * len(script.scenes)
        cues = build_cues(script, durations)
        self.assertTrue(cues)
        for cue in cues:
            self.assertGreaterEqual(cue.start, 0)
            self.assertLessEqual(cue.end, sum(durations) + 0.001)
            self.assertLess(cue.start, cue.end)

    def test_srt_and_ass_render(self):
        path = Path(__file__).resolve().parents[1] / "shortsmith" / "data" / "demo-zh.json"
        script = load_script(path)
        durations = [5.0] * len(script.scenes)
        cues = build_cues(script, durations)
        srt = to_srt(cues)
        self.assertIn("-->", srt)
        self.assertIn("00:00:", srt)
        ass = to_ass(script, cues, sum(durations), durations=durations)
        self.assertIn("[V4+ Styles]", ass)
        self.assertIn("Style: Caption", ass)
        self.assertIn("Dialogue:", ass)
        self.assertIn("SHORTSMITH", ass)
        self.assertEqual(ass.count("Dialogue: 2,"), 80)


if __name__ == "__main__":
    unittest.main()
