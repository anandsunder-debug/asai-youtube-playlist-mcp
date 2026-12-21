import tempfile
import unittest
from pathlib import Path

from PIL import Image
from free_cpu_worker import make_card, wrap_text


class FreeCpuRendererTests(unittest.TestCase):
    def test_wrap_text_preserves_all_words(self):
        image = Image.new("RGB", (500, 500))
        from PIL import ImageDraw, ImageFont
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default()
        lines = wrap_text("ASAI creates Telugu content with a free renderer", draw, font, 120)
        self.assertGreater(len(lines), 1)
        self.assertEqual(" ".join(lines), "ASAI creates Telugu content with a free renderer")

    def test_make_card_creates_portrait_png(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scene.png"
            make_card("మల్లన్నా! బిగ్ బాస్ ఫైనల్ చూశావా?", 1, path)
            self.assertTrue(path.exists())
            with Image.open(path) as image:
                self.assertEqual(image.size, (1080, 1920))
                self.assertEqual(image.format, "PNG")


if __name__ == "__main__":
    unittest.main()
