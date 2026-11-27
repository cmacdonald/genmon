import tempfile
import unittest
from pathlib import Path

from genmon.graph import pillow_available, render_image
from genmon.logstore import Entry

try:
    from PIL import Image
except ImportError:  # pragma: no cover - depends on environment
    Image = None


@unittest.skipUnless(pillow_available(), "Pillow is not installed")
class GraphTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.path = Path(self._temporary.name) / "graph.png"
        self.now = 1700000000

    def render(self, entries):
        render_image(
            self.path,
            entries,
            now=self.now,
            width=500,
            height=60,
            minutes_per_pixel=3,
        )

    def pixel(self, x, y):
        with Image.open(self.path) as image:
            return image.convert("RGB").getpixel((x, y))

    def test_png_signature_and_dimensions(self):
        self.render([Entry(self.now, 1)])
        self.assertEqual(self.path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        with Image.open(self.path) as image:
            self.assertEqual(image.size, (500, 60))

    def test_ok_is_green(self):
        self.render([Entry(self.now, 1)])
        self.assertEqual(self.pixel(0, 0), (0x00, 0xE6, 0x00))

    def test_slow_is_yellow(self):
        self.render([Entry(self.now, -1)])
        self.assertEqual(self.pixel(0, 0), (0xF0, 0xF0, 0x00))

    def test_down_is_red(self):
        self.render([Entry(self.now, 0)])
        self.assertEqual(self.pixel(0, 0), (0xF0, 0x00, 0x00))

    def test_older_sample_is_further_right(self):
        self.render([Entry(self.now - 180, 1)])
        # 180 seconds ago rounds to three minutes, and the default scale is
        # three minutes per pixel, so the block starts at x=1.
        self.assertEqual(self.pixel(1, 0), (0x00, 0xE6, 0x00))

    def test_sample_outside_range_is_not_drawn(self):
        self.render([Entry(self.now - 2000 * 60, 0)])
        self.assertEqual(self.pixel(0, 0), (0xFF, 0xFF, 0xFF))

    def test_creates_parent_directory(self):
        nested = Path(self._temporary.name) / "a" / "b" / "graph.png"
        render_image(
            nested,
            [Entry(self.now, 1)],
            now=self.now,
            width=100,
            height=60,
            minutes_per_pixel=3,
        )
        self.assertTrue(nested.exists())


if __name__ == "__main__":
    unittest.main()
