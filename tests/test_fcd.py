"""Unit tests for Rikimaru FCD computation."""
import unittest
import numpy as np
from src.compute_fcd import compute_fcd_arrays


class TestFCD(unittest.TestCase):
    def test_fcd_value_range_and_nodata(self):
        b02 = np.array([[0.05, 0.15, 0.0]], dtype=np.float32)
        b03 = np.array([[0.06, 0.16, 0.0]], dtype=np.float32)
        b04 = np.array([[0.04, 0.20, 0.0]], dtype=np.float32)
        b08 = np.array([[0.50, 0.22, 0.0]], dtype=np.float32)
        b11 = np.array([[0.12, 0.35, 0.0]], dtype=np.float32)

        fcd, pcts = compute_fcd_arrays(b02, b03, b04, b08, b11)
        self.assertEqual(int(fcd[0, 2]), 255)  # Zero reflectance -> NoData
        self.assertTrue(0 <= int(fcd[0, 0]) <= 100)
        self.assertTrue(int(fcd[0, 0]) > int(fcd[0, 1]))  # Forest > Bare soil


if __name__ == "__main__":
    unittest.main()
