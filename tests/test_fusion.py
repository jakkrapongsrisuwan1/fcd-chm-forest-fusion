"""Unit tests for FCD x CHM false-positive filtering and Thai Rai conversion."""
import unittest
import numpy as np
from src.fuse_fcd_chm import fuse_fcd_and_chm, summarize_fusion_areas, HA_TO_RAI


class TestFusion(unittest.TestCase):
    def test_false_positive_crop_filtering(self):
        # Pixels: [Bare, Tall Grass (FCD=80, H=2m), Open Forest, Mod Forest, Dense Forest]
        fcd = np.array([[10, 80, 35, 65, 88]], dtype=np.uint8)
        chm = np.array([[0.2, 2.0, 8.0, 14.0, 22.0]], dtype=np.float32)

        fused, filtered = fuse_fcd_and_chm(fcd, chm, min_height_m=5.0, min_fcd_pct=20.0)
        self.assertEqual(fused[0].tolist(), [0, 1, 2, 3, 4])
        # Tall grass must be masked to 0 in filtered_fcd
        self.assertEqual(int(filtered[0, 1]), 0)
        self.assertEqual(int(filtered[0, 4]), 88)

    def test_area_summary_rai_conversion(self):
        # 100 pixels at 10m x 10m = 10,000 m2 = 1.0 ha = 6.25 Thai Rai
        fused = np.full((10, 10), 4, dtype=np.uint8)
        df = summarize_fusion_areas(fused, pixel_size_m=10.0)
        dense_row = df[df["class_id"] == 4].iloc[0]
        self.assertAlmostEqual(dense_row["area_ha"], 1.0, places=2)
        self.assertAlmostEqual(dense_row["area_rai"], HA_TO_RAI, places=2)

    def test_shape_mismatch_raises(self):
        with self.assertRaises(ValueError):
            fuse_fcd_and_chm(np.zeros((10, 10), dtype=np.uint8), np.zeros((10, 12), dtype=np.float32))


if __name__ == "__main__":
    unittest.main()
