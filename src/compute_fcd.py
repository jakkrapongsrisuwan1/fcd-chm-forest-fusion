"""
Rikimaru Forest Canopy Density (FCD) Computation Module.
Computes AVI, BI, SI -> VD, SSI -> FCD (0-100%).
Includes OOM-safe decimated percentile sampling and block-by-block GeoTIFF processing.
"""
from pathlib import Path
from typing import Dict, Tuple
import numpy as np


def compute_fcd_arrays(
    b02: np.ndarray,
    b03: np.ndarray,
    b04: np.ndarray,
    b08: np.ndarray,
    b11: np.ndarray,
    percentiles: Dict[str, Tuple[float, float]] = None,
) -> Tuple[np.ndarray, Dict[str, Tuple[float, float]]]:
    """
    Compute Rikimaru FCD (0-100%, uint8, nodata=255) from surface reflectance arrays [0, 1].
    """
    valid = (b04 > 0) & (b08 > 0) & ~np.isnan(b04) & ~np.isnan(b08)

    # 1. Advanced Vegetation Index (AVI)
    avi = np.where((b08 - b04) > 0, np.cbrt(np.maximum(0.0, b08 * (1.0 - b04) * (b08 - b04))), 0.0)

    # 2. Bare Soil Index (BI)
    bi = ((b11 + b4_safe(b04)) - (b08 + b02)) / ((b11 + b4_safe(b04)) + (b08 + b02) + 1e-6)

    # 3. Shadow Index (SI)
    si = np.cbrt(np.clip((1.0 - b02) * (1.0 - b03) * (1.0 - b04), 0.0, 1.0))

    if percentiles is None:
        if not np.any(valid):
            return np.full(b04.shape, 255, dtype=np.uint8), {}
        percentiles = {
            "avi": tuple(np.percentile(avi[valid], [1, 99]).tolist()),
            "bi": tuple(np.percentile(bi[valid], [1, 99]).tolist()),
            "si": tuple(np.percentile(si[valid], [1, 99]).tolist()),
        }

    avi_lo, avi_hi = percentiles["avi"]
    bi_lo, bi_hi = percentiles["bi"]
    si_lo, si_hi = percentiles["si"]

    avi_n = np.clip((avi - avi_lo) / (avi_hi - avi_lo + 1e-6), 0.0, 1.0) * 100.0
    bi_n = np.clip((bi - bi_lo) / (bi_hi - bi_lo + 1e-6), 0.0, 1.0) * 100.0
    ssi = np.clip((si - si_lo) / (si_hi - si_lo + 1e-6), 0.0, 1.0) * 100.0

    # Vegetation Density (VD): High AVI + Low Bare Soil
    vd = np.clip(0.5 * avi_n + 0.5 * (100.0 - bi_n), 0.0, 100.0)

    # Forest Canopy Density (FCD): 0 - 100%
    fcd = np.sqrt(np.maximum(0.0, vd * ssi + 1.0)) - 1.0
    fcd_u8 = np.where(valid, np.clip(np.round(fcd), 0, 100), 255).astype(np.uint8)
    return fcd_u8, percentiles


def b4_safe(arr: np.ndarray) -> np.ndarray:
    return np.nan_to_num(arr, nan=0.0)


def compute_fcd_from_geotiff(s2_tif: Path, out_fcd_tif: Path, sample_step: int = 10) -> Path:
    """
    OOM-safe block-by-block FCD calculation on a multi-band Sentinel-2 GeoTIFF
    (Band order: 1=B02, 2=B03, 3=B04, 4=B08, 5=B11).
    Uses GDAL decimated read (out_shape) for global p1-p99 calibration without loading full raster.
    """
    import rasterio
    from rasterio.enums import Resampling
    from tqdm import tqdm

    with rasterio.open(s2_tif) as src:
        out_h = max(1, src.height // sample_step)
        out_w = max(1, src.width // sample_step)

        b02_s = src.read(1, out_shape=(out_h, out_w), resampling=Resampling.nearest).astype(np.float32) / 10000.0
        b03_s = src.read(2, out_shape=(out_h, out_w), resampling=Resampling.nearest).astype(np.float32) / 10000.0
        b04_s = src.read(3, out_shape=(out_h, out_w), resampling=Resampling.nearest).astype(np.float32) / 10000.0
        b08_s = src.read(4, out_shape=(out_h, out_w), resampling=Resampling.nearest).astype(np.float32) / 10000.0
        b11_s = src.read(5, out_shape=(out_h, out_w), resampling=Resampling.nearest).astype(np.float32) / 10000.0

        _, global_pcts = compute_fcd_arrays(b02_s, b03_s, b04_s, b08_s, b11_s)
        print(f"[INFO] Global FCD calibration bounds (p1-p99): {global_pcts}")

        profile = src.profile.copy()
        profile.update(count=1, dtype="uint8", nodata=255, tiled=True, blockxsize=512, blockysize=512, compress="DEFLATE")

        windows = [win for _, win in src.block_windows(1)]
        with rasterio.open(out_fcd_tif, "w", **profile) as dst:
            for win in tqdm(windows, desc="Computing FCD 10m"):
                b02 = src.read(1, window=win).astype(np.float32) / 10000.0
                b03 = src.read(2, window=win).astype(np.float32) / 10000.0
                b04 = src.read(3, window=win).astype(np.float32) / 10000.0
                b08 = src.read(4, window=win).astype(np.float32) / 10000.0
                b11 = src.read(5, window=win).astype(np.float32) / 10000.0
                fcd_u8, _ = compute_fcd_arrays(b02, b03, b04, b08, b11, percentiles=global_pcts)
                dst.write(fcd_u8, 1, window=win)

    print(f"[INFO] Saved FCD GeoTIFF: {out_fcd_tif}")
    return out_fcd_tif
