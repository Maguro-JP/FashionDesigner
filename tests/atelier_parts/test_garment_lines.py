"""服の線の直し（garment_lines）。ボタンを閉じた 1 本の線で引き、切れた折り目をつなぎ、服の外と、折り目の見えない所は変えない。

    cd <AtelIer>; ATELIER_GARMENT_DIR=<この拡張の atelier_parts> PYTHONPATH=.:<この置き場> python3 -m unittest test_garment_lines
"""
import unittest

import numpy as np
from PIL import Image, ImageDraw

from atelier.garment import garment_lines


class GarmentLinesTest(unittest.TestCase):
    def setUp(self):
        """明るい布に、ボタンが 1 つと、上から下まで続く折り目が 1 本。布の右の外は背景"""
        self.picture = Image.new("RGB", (400, 400), (230, 220, 205))
        d = ImageDraw.Draw(self.picture)
        d.ellipse((94, 94, 106, 106), fill=(40, 35, 35))
        d.line((200, 40, 200, 360), fill=(120, 105, 95), width=3)
        d.line((350, 40, 350, 360), fill=(120, 105, 95), width=3)
        self.labels = np.zeros((400, 400), np.uint8)
        self.labels[20:380, 20:300] = 4
        self.hook = [(95.0, 98.0), (99.0, 94.0), (105.0, 97.0)]             # ボタンの切れ端
        self.fold = [[(200.0, 40.0), (200.0, 190.0)], [(200.0, 206.0), (200.0, 360.0)]]
        self.outside = [[(350.0, 40.0), (350.0, 190.0)], [(350.0, 206.0), (350.0, 360.0)]]

    def improve(self, lines, labels=None):
        return garment_lines.improve(self.picture, lines, len(lines), self.labels if labels is None else labels)[0]

    def test_a_button_becomes_one_closed_line(self):
        got = self.improve([self.hook])
        self.assertEqual(len(got), 1)
        self.assertEqual(tuple(got[0][0]), tuple(got[0][-1]))
        reach = [np.hypot(x - 100, y - 100) for x, y in got[0]]
        self.assertGreater(min(reach), 4)
        self.assertLess(max(reach), 9)

    def test_a_broken_fold_is_joined_only_on_the_garment(self):
        button_and = self.improve([*self.fold, *self.outside])
        spans = sorted((round(p[0][0]), round(abs(p[-1][1] - p[0][1]))) for p in button_and if p[0] != p[-1])
        self.assertEqual(spans, [(200, 320), (350, 150), (350, 154)])

    def test_no_line_is_added_where_the_picture_shows_no_fold(self):
        flat = [[(250.0, 40.0), (250.0, 190.0)], [(250.0, 206.0), (250.0, 360.0)]]
        self.assertEqual([p for p in self.improve(flat) if p[0] != p[-1]], flat)

    def test_a_picture_without_a_garment_is_left_alone(self):
        lines = [self.hook, *self.fold]
        self.assertIs(garment_lines.improve(self.picture, lines, 3, None)[0], lines)
        self.assertIs(self.improve(lines, np.zeros((400, 400), np.uint8)), lines)


if __name__ == "__main__":
    unittest.main()
