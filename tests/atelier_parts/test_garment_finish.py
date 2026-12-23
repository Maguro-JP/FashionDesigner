"""服の色の直し（garment_finish）。紺色のコートを頼んだのに青緑に塗れた布だけを紺色へ寄せ、布の外の画素を変えない。

    cd <AtelIer>; ATELIER_GARMENT_DIR=<この拡張の atelier_parts> PYTHONPATH=.:<この置き場> python3 -m unittest test_garment_finish
"""
import unittest

import numpy as np
from PIL import Image

from atelier.garment import garment_finish


class GarmentColorTest(unittest.TestCase):
    def test_only_a_navy_request_is_corrected(self):
        self.assertTrue(garment_finish.requested("1girl, navy blue coat"))
        self.assertTrue(garment_finish.requested("紺色のコートの人"))
        self.assertFalse(garment_finish.requested("1girl, red coat"))
        self.assertFalse(garment_finish.requested("navy hair"))

    def test_the_cloth_turns_navy_and_nothing_else_changes(self):
        picture = np.full((80, 80, 3), (240, 220, 200), np.uint8)
        cloth = np.zeros((80, 80), bool)
        cloth[20:60, 20:60] = True
        picture[cloth] = (40, 90, 100)
        after = np.asarray(garment_finish.correct(Image.fromarray(picture), cloth).convert("RGB"))
        self.assertTrue((after[~cloth] == picture[~cloth]).all())
        r, g, b = after[35:45, 35:45].reshape(-1, 3).mean(0)
        self.assertLess(g, b)      # 青緑ではなく、青が緑より強い
        self.assertLess(r, 70)


if __name__ == "__main__":
    unittest.main()
