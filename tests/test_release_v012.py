"""Regression checks for compact GIF and English-language reviewer."""
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from demo_generator import generate_demo
from robointer_adapter import load_json_episode
from oscf_capture_guardian import run_one
from episode_server import make_gif, draw_annotated_frame, read_video_frame


class CompactGifReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.video, ann = generate_demo(cls.root, 'fault')
        cls.report = run_one(cls.video, load_json_episode(ann), cls.root / 'run', 'SYNTHETIC_FAULT', 'none')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_gif_smaller_resolution_and_temporal_sampling(self):
        target = self.root / 'compact_test.gif'
        make_gif(self.video, self.report, target, self.report['events'][0]['id'])
        self.assertTrue(target.is_file())
        with Image.open(target) as gif:
            self.assertLessEqual(gif.width, 480)
            self.assertGreaterEqual(gif.n_frames, 5)
            self.assertLess(gif.n_frames, self.report['frame_count'])
            # Compact preview is meant to be short, not the entire episode.
            total_ms = 0
            for i in range(gif.n_frames):
                gif.seek(i)
                total_ms += gif.info.get('duration', 0)
            self.assertGreater(total_ms, 500)
            self.assertLess(total_ms, 4500)

    def test_frame_rendering_keeps_old_default_path(self):
        frame = read_video_frame(self.video, 5)
        old = draw_annotated_frame(frame, self.report, 5)
        self.assertEqual(old.size, (640, 360))
        new = draw_annotated_frame(frame, self.report, 5, max_width=480, thumbnail_first=True)
        self.assertEqual(new.size, (480, 270))

    def test_viewer_is_english_only(self):
        text = (Path(__file__).parents[1] / 'web' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('<html lang="en">', text)
        self.assertIn('Play frames', text)
        self.assertIn('Export preview GIF', text)
        self.assertIn('End-of-episode recommendation', text)
        self.assertFalse(re.search(r'[\u4e00-\u9fff]', text))


if __name__ == '__main__':
    unittest.main()
